// SPDX-License-Identifier: GPL-3.0-or-later
/* THE STUDIO EDITOR ON THE DEVICE (a0.7.1, lane 3D; docs/app-ui.md, "The editor (3D)" and its eight decisions):

     deno run --allow-all tests/app_editor.mjs            (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)
     ED_SHOTS=<dir> deno run --allow-all tests/app_editor.mjs   also photographs the built screens in the five forms
                                                                (and each layout), with an index.html contact sheet
     ED_ONLY=forms,trip,draft,back,note,fixb,review,broken   runs only those parts

   Through the launcher's harness (tests/lib/applaunch.mjs): the device in a seeded tree, the device's limits on, headless,
   BY TOUCH (CDP taps, touch scrolls); the keyboard by a shrunken viewport.  A real studio document
   (tests/app_editor_sample.md) is made in the device's tree; what is saved is read from the document's own file:
     * the five forms: no sideways scroll, every target >= 48 px; the default layout (one at a time, side by side on a
       tablet sideways); the keyboard up: the insert row with ⋯ More on the screen, the caret above it while typing,
       at the end of the text and after a wrap; a phone sideways shows only the text and the row (decision 2);
     * the layout switch on every form (One at a time, Side by side, Stacked), remembered per form across a reload;
       side by side keeps the scroll together; the switch Preview | Text keeps the same words in view;
     * decision 1 the row; 3 and 4 the LaTeX drawing and the maths sheets from More; 5 a tap marks a block and gives
       a 48 px ✎, its sheet goes to the text; 7 Title and languages writes the header; 6 back closes at once, the
       draft kept, the document page and the shelf say "Changes not saved yet" (Continue, Save them, Throw away);
     * real round trips: text typed, a selection wrapped by [tl], a picture (the device's chooser) and a recording
       (the fake microphone) inserted, an exercise added through 3C's form, a footnote, saved -> in the file;
       a rename, a name in use answered in the kit's dialog;
     * the draft across a reload and a server restart; the back order (sheet, ✎ mark, preview -> text, leave);
     * a note in a book's seam: + makes it, the editor opens as a page of its own, typed, saved, ← back to the
       reader at the same seam;
   and last the suite's own check: deliberately broken code (served through page.route) must make its checks fail.

   ITS WAITS (a0.8.7 tests rework, lane 2): no fixed pause between gestures.  After each one the suite waits for what
   the gesture leads to on the page -- the form the kit measured (html[data-form]), the keyboard it saw
   (html[data-keyboard], the insert row shown), a sheet in (.dk-in) or gone, the pane shown, the draft on the server,
   the file written -- and then for the page to stand still (rest(): its scroll, the field's own scroll, the sheets,
   the row's place, the running animations), which takes the kit's own timers (the caret kept above the row 50-200 ms
   after a change, the panes lined up 30-120 ms after) with it.  The taps are the toolbox's (the target standing
   still, nothing covering it). */
import { startDevice } from './lib/applaunch.mjs';
import { check, done, until, onPage, still, watch, sleep, tap as fingerTap } from './lib/check.mjs';

// the suite's verdicts, in its own order (name, ok, detail): the toolbox's soft check, the detail cut as before
function verdict(name, ok, detail = '') {
  check(!!ok, name, ok || detail === '' || detail === undefined ? undefined : String(detail).slice(0, 400));
  return !!ok;
}
const HOME = Deno.env.get('HOME');
const RUN = HOME + '/.cache/parseh-tests-tmp/app-editor-run';
const SHOTS = Deno.env.get('ED_SHOTS') || '';
const ONLY = (Deno.env.get('ED_ONLY') || '').split(',').filter(Boolean);
const want = part => !ONLY.length || ONLY.includes(part);
const HERE = new URL('.', import.meta.url).pathname;
const PNG = HERE + '../lib/icons/apple-touch-icon.png';
const SAMPLE = await Deno.readTextFile(HERE + 'app_editor_sample.md');
try { await Deno.remove(RUN, {recursive: true}); } catch (_) {}
const dev = await startDevice({form: 'phone', headless: true, tree: 'seeded', limits: true, run: RUN + '/dev'});
let p = dev.page;
const flags = {};
p.on('pageerror', e => { if (!flags.stack) { flags.stack = e.stack; console.log('  PAGEERROR ' + String(e.stack).slice(0, 900)); } });
await p.context().grantPermissions(['microphone', 'clipboard-read', 'clipboard-write'], {origin: dev.base});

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
// the document's file on the device's disk: what was saved, read from where the store keeps it
async function fileOf(id) {
  const found = [];
  async function walk(dir, depth) {
    if (depth > 3) return;
    try {
      for await (const e of Deno.readDir(dir)) {
        const pth = dir + '/' + e.name;
        if (e.isDirectory) await walk(pth, depth + 1);
        else if (e.name.endsWith('.md') && pth.includes(id)) found.push(pth);
      }
    } catch (_) {}
  }
  await walk(dev.tree + '/library', 0);
  return found.length ? await Deno.readTextFile(found[0]) : '';
}
async function dropDrafts() {
  const j = (await get('/__drafts')).json || {};
  for (const d of j.drafts || []) if (/^(editor|llm|rec):/.test(d.key)) await send('DELETE', '/__drafts/' + encodeURIComponent(d.key));
}
async function newDoc(md) {
  const r = await send('POST', '/studio/api/docs', {markdown: md});
  const j = r.json || {};
  if (!(j.meta || j).id) throw Error('the document was not made: ' + r.status + ' ' + JSON.stringify(j).slice(0, 200));
  return (j.meta || j).id;
}

/* ---------------- touch */
async function rect(sel) {
  return await p.evaluate(s => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null;
    const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height, top: r.top, bottom: r.bottom, left: r.left, right: r.right}; }, sel);
}
// a finger's tap on the target's middle, through the toolbox (it waits for the target to stand still, scrolled into
// view, and refuses one that something covers)
const tap = sel => fingerTap(p, sel, 'a tap on ' + sel);
/* THE PREVIEW DRAWN FROM THE TEXT AS IT IS: the editor draws it again 350 ms after the last change (a POST to
   /api/preview), puts the new blocks in and lines the panes up -- which scrolls the preview and takes a block's mark
   away.  Its own record of what it drew is private (editor.js appDrawn), so the requests are counted here: none on
   its way, and none set out for 600 ms (longer than the editor's 350 ms), then the page at rest. */
const previewAsks = {sent: 0, back: 0};
p.on('request', r => { if (/\/api\/preview$/.test(new URL(r.url()).pathname)) previewAsks.sent++; });
const previewBack = r => { if (/\/api\/preview$/.test(new URL(r.url()).pathname)) previewAsks.back++; };
p.on('requestfinished', previewBack);
p.on('requestfailed', previewBack);
async function previewDrawn() {
  await still(() => previewAsks.sent + '/' + previewAsks.back, 'the preview\'s requests', {quiet: 600, ms: 20000});
  await until(() => previewAsks.sent === previewAsks.back, 'the preview drawn (no request on its way)', {ms: 20000});
  await rest('the preview drawn and lined up');
}
// a tap where the target IS, the page not scrolled to it first: the ✎ goes with any scroll of the preview (the kit
// clears the mark on its scroller's scroll), so a target half off the screen is tapped at the middle of what is seen
async function tapInPlace(sel) {
  const box = await still(() => p.evaluate(s => { const e = document.querySelector(s); if (!e || e.hidden || !e.getClientRects().length) return null;
    const r = e.getBoundingClientRect(), x0 = Math.max(0, r.left), x1 = Math.min(innerWidth, r.right), y0 = Math.max(0, r.top), y1 = Math.min(innerHeight, r.bottom);
    const x = (x0 + x1) / 2, y = (y0 + y1) / 2, h = document.elementFromPoint(x, y);
    return {x: Math.round(x), y: Math.round(y), hit: !!h && (h === e || e.contains(h))}; }, sel), sel + ' standing still', {quiet: 120, ms: 5000});
  if (!box || !box.hit) throw new Error('FAIL: a tap on ' + sel + ': not on the screen, or covered there (' + JSON.stringify(box) + ')');
  await p.touchscreen.tap(box.x, box.y);
}
// Layout and ＋ are in ⋯ (the review's lane C, F4; the owner's decision 1 moved the layout switch there)
async function viaMore(id) {
  await tap('#ae-more');
  await waitFor(() => document.querySelector('.ae-moresheet.dk-in'), null, 15000, 'the ⋯ sheet in');
  await tap('.ae-moresheet.dk-in #' + id);
}
// a tap at a point of a block (its corner, not its middle: the block is what is tapped, wherever the finger lands)
async function tapAt(x, y) { await p.touchscreen.tap(x, y); }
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
/* THE PAGE AT REST: what a gesture moves -- the window's scroll, the text's own scroll, the panes, the sheets (in,
   sliding, gone), the insert row's place, the notices, the form and the keyboard the kit measured, the layout drawn,
   the running animations -- read until it has stood still for `quiet` ms.  The kit's timers after a change (the
   caret kept above the row at 50, 140 and 200 ms; the panes lined up at 30, 60 and 120 ms) end inside it. */
function layoutNow() {
  const box = e => { if (!e || !e.getClientRects().length) return null; const r = e.getBoundingClientRect();
    return [Math.round(r.top), Math.round(r.left), Math.round(r.width), Math.round(r.height)]; };
  const s = document.querySelector('#src'), pv = document.querySelector('.preview-scroll'), h = document.documentElement;
  return {y: Math.round(scrollY), st: s ? Math.round(s.scrollTop) : null, pv: pv ? Math.round(pv.scrollTop) : null,
    src: box(s), pane: box(document.querySelector('.preview-pane')), pen: box(document.querySelector('#ae-pencil')),
    sheets: [...document.querySelectorAll('.dk-sheet, .dk-scrim')].map(x => x.className + JSON.stringify(box(x))),
    rows: [...document.querySelectorAll('.dk-keybar')].map(x => x.hidden ? '-' : x.style.transform + JSON.stringify(box(x))),
    notices: box(document.querySelector('.dk-notices')), form: h.getAttribute('data-form'), kb: h.getAttribute('data-keyboard'),
    layout: h.getAttribute('data-ae-layout'), url: location.pathname,
    moving: document.getAnimations().filter(a => a.playState === 'running' && Number.isFinite(a.effect.getComputedTiming().endTime)).length};
}
const rest = (what = 'the page', quiet = 300) =>
  still(() => p.evaluate(layoutNow).catch(e => 'reading: ' + String(e).split('\n')[0]), what + ' at rest', {quiet, ms: 20000});
// the form the kit measures for each of the launcher's (lib/devkit.js formOf: short under 500 px high, then by width)
const KIT_FORM = {'phone': 'narrow', 'phone-sideways': 'short', 'split': 'medium', 'tablet': 'medium', 'tablet-sideways': 'wide'};
async function turned(f) {
  await dev.turn(f);
  if (!p.url().startsWith(dev.base)) return;          // no page of the device's yet (the first turn): nothing to measure
  await waitFor(k => document.documentElement.getAttribute('data-form') === k, KIT_FORM[f], 10000, 'the kit measuring the ' + f + ' form');
  await rest('the page turned to ' + f);
}
// the keyboard up: the kit has seen it (data-keyboard) and shows the insert row, the caret kept above it
async function kbUp() {
  await dev.keyboard(true);
  await waitFor(() => document.documentElement.getAttribute('data-keyboard') === 'up' &&
    [...document.querySelectorAll('.dk-keybar')].some(x => !x.hidden), null, 10000, 'the keyboard seen and the insert row shown');
  await rest('the row and the caret with the keyboard up');
}
async function kbDown() {
  await dev.keyboard(false);
  await waitFor(() => !document.documentElement.hasAttribute('data-keyboard'), null, 10000, 'the keyboard seen down');
  await rest('the page with the keyboard down');
}
// what a back can close in the editor: the sheets in, the block marked, the cloud, the pane shown
const backState = () => p.evaluate(() => ({sheets: document.querySelectorAll('.dk-sheet.dk-in').length,
  picked: !!document.querySelector('.dk-picked'), shown: window.__appEdit ? __appEdit.P.shown() : null,
  cloud: [...document.querySelectorAll('.fapal')].filter(c => getComputedStyle(c).display !== 'none').length,
  more: !!document.querySelector('.dk-keybar-more'), path: location.pathname})).catch(() => 'leaving');
const sheetIn = cls => p.evaluate(c => !!document.querySelector('.dk-sheet.dk-in' + c), cls);
async function openEditor(id, query = '') {
  await dev.open('/studio/doc/' + id + '/edit' + query);
  await waitFor(() => window.__appEdit && document.querySelectorAll('#sheet [data-src-line]').length > 3, null, 20000, 'the editor and its preview');
  await waitFor(() => document.fonts.status === 'loaded', null, 15000, 'the fonts in');
  await rest('the editor opened');
}
// the source's caret put somewhere (by the page: a finger's tap on a line of a textarea lands on that line)
async function caretAt(index) {
  await p.evaluate(i => { const s = document.querySelector('#src'); s.focus(); const k = i < 0 ? s.value.length : i; s.setSelectionRange(k, k); }, index);
  await rest('the caret placed');
}
async function caret() {
  return await p.evaluate(() => {
    const c = Devkit.caret(document.querySelector('#src'));
    const bar = [...document.querySelectorAll('.dk-keybar')].find(x => !x.hidden);
    const vv = window.visualViewport;
    return {top: c.top, bottom: c.bottom, barTop: bar ? bar.getBoundingClientRect().top : (vv ? vv.height : innerHeight),
            bar: !!bar, h: innerHeight};
  });
}
const caretOk = c => c.bar && c.bottom <= c.barTop + 1 && c.top >= -1;

/* ---------------- measured on every screen: rules 3.1, 3.12 */
async function measure(label) {
  const m = await p.evaluate(() => {
    const small = [];
    for (const el of document.querySelectorAll('a[href],button,input,select,textarea,[role=button]')) {
      const cs = getComputedStyle(el);
      if (!el.getClientRects().length || cs.visibility === 'hidden' || el.type === 'hidden' || cs.display === 'none') continue;
      // the rendered document is studying as it is (the preview); running text's links; hidden computer controls
      if (el.closest('#sheet, [aria-hidden=true], .dk-keybar[hidden], header.topbar, #editor-livebar')) continue;
      if (el.tagName === 'A' && el.parentElement.closest('p') && !el.classList.contains('dk-btn')) continue;
      const r = el.getBoundingClientRect();
      if (r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) continue;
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
const DOC = await newDoc(SAMPLE);
console.log('the document: ' + DOC);

/* ======================= 1. the five forms ======================= */
async function forms() {
  console.log('\nthe five forms');
  await p.evaluate(() => { try { Object.keys(localStorage).filter(k => /^parseh_editor_layout:/.test(k)).forEach(k => localStorage.removeItem(k)); } catch (e) {} });
  for (const f of ORDER) {
    await turned(f);
    // the split and a tablet upright are one form of the kit's (medium): each starts from the default
    await p.evaluate(() => { try { Object.keys(localStorage).filter(k => /^parseh_editor_layout:/.test(k)).forEach(k => localStorage.removeItem(k)); } catch (e) {} });
    await openEditor(DOC);
    const lay = await p.evaluate(() => ({mode: __appEdit.P.mode(), form: Devkit.form(), sw: !document.querySelector('#ae-switch').hidden}));
    verdict(`${f}: the layout by default — ${f === 'tablet-sideways' ? 'side by side' : 'one at a time'} (decision 2)`,
      lay.mode === (f === 'tablet-sideways' ? 'two' : 'one') && lay.sw === (lay.mode === 'one'), JSON.stringify(lay));
    // the one app bar (the review's lane C, F4): ← · the title · Preview/Text · Save · ⋯ in ONE row; Layout and ＋ in ⋯
    // (a0.7.3: ⌂ home stands beside ← when the row has room for it)
    const eb = await p.evaluate(() => {
      const b = document.querySelector('.dk-bar.ae-bar'), vis = e => !!e && e.getClientRects().length > 0 && getComputedStyle(e).display !== 'none';
      const ctl = b ? [...b.querySelectorAll('button,a[href]')].filter(vis) : [];
      return {bar: !!b, rows: new Set(ctl.map(c => Math.round(c.getBoundingClientRect().top))).size,
              ids: ctl.map(c => c.id || c.getAttribute('data-dk-bar-item') || c.className.split(' ')[0]), over: ctl.some(c => c.getBoundingClientRect().right > innerWidth + 0.5),
              layoutInBar: !!document.querySelector('.dk-bar #ae-layout, .dk-bar #ae-add')};
    });
    verdict(`${f}: F4 — the bar is ← · (⌂) · title · ${lay.mode === 'one' ? 'Preview · ' : ''}Save · ⋯, one row; Layout and ＋ are in ⋯`,
      eb.bar && eb.rows === 1 && !eb.over && !eb.layoutInBar &&
      eb.ids.filter((x, i) => !(x === 'home' && i === 1)).join(',') === ['ae-back', 'ae-title'].concat(lay.mode === 'one' ? ['ae-switch'] : []).concat(['ae-save', 'ae-more']).join(','),
      JSON.stringify(eb));
    await measure(`${f}: the editor`);
    await shot(`${f}--01-text`, 'the editor, its default layout');
    // the keyboard up: the row with More on the screen, the caret above it at the end of the text
    await caretAt(-1);
    await kbUp();
    const kb = await p.evaluate(() => {
      const bar = [...document.querySelectorAll('.dk-keybar')].find(x => !x.hidden);
      const more = bar && bar.querySelector('[data-dk=more]');
      const r = more && more.getBoundingClientRect();
      const keys = bar ? [...bar.querySelectorAll('.dk-keybar-row:not([hidden]) [data-dk-key]')].map(b => b.getAttribute('data-dk-key')) : [];
      const vis = s => { const e = document.querySelector(s); return !!(e && e.getClientRects().length && getComputedStyle(e).display !== 'none'); };
      return {bar: !!bar, more: !!r && r.right <= innerWidth + 0.5 && r.left >= 0 && r.width >= 47.5, keys,
              head: vis('.ae-bar'), preview: vis('.preview-pane'), form: Devkit.form()};
    });
    verdict(`${f}: keyboard up — the insert row, ⋯ More on the screen (kit item 3)`, kb.bar && kb.more, JSON.stringify(kb));
    verdict(`${f}: decision 1 — the row is ↺ [tl] ● [^] ZWNJ, then ⋯`, kb.keys.join(',') === 'undo,tl,colour,note,zwnj', kb.keys.join(','));
    if (f === 'phone-sideways')
      verdict('phone sideways, keyboard up: only the text and the insert row (2A, decision 2)', !kb.head && !kb.preview, JSON.stringify(kb));
    let c = await caret();
    verdict(`${f}: the caret at the end of the text stands above the row`, caretOk(c), JSON.stringify(c));
    await p.keyboard.insertText('\nTyped on the device.');
    await rest('the text after typing');
    c = await caret();
    verdict(`${f}: typing — the caret kept above the row`, caretOk(c), JSON.stringify(c));
    // a job's result announced while typing (the kit's notice, a0.7.2 W4.2): it covers neither the insert row, nor
    // the line being typed, nor the bar's buttons, and the focus stays in the text
    await p.evaluate(() => Devkit.notice('n'.repeat(24), 'Drawings ready', 'Drawing for the lesson — drawn on Desk computer.',
                                         '/m/settings/jobs/'));
    await waitFor(() => !!document.querySelector('.dk-notices .dk-notice'), null, 5000, "the job's notice shown");
    await rest("the notice in its place, the field kept above it");
    const nt = await p.evaluate(() => {
      const box = e => { if (!e || !e.getClientRects().length) return null; const r = e.getBoundingClientRect();
                         return {top: r.top, bottom: r.bottom, left: r.left, right: r.right}; };
      const cut = (a, b) => !!a && !!b && a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
      const n = box(document.querySelector('.dk-notices'));
      const bar = box([...document.querySelectorAll('.dk-keybar')].find(x => !x.hidden));
      const c = Devkit.caret(document.querySelector('#src'));
      const line = {top: c.top, bottom: c.bottom, left: 0, right: innerWidth};
      const acts = [...document.querySelectorAll('.ae-bar button, .ae-bar a[href]')].filter(e => e.getClientRects().length).map(box);
      return {n, bar, line, over: {row: cut(n, bar), caret: cut(n, line), bar: acts.some(a => cut(n, a))},
              inView: !!n && n.top >= 0 && n.bottom <= (visualViewport ? visualViewport.height : innerHeight) + 1,
              focus: document.activeElement === document.querySelector('#src')};
    });
    verdict(`${f}: keyboard up — a job's notice covers neither the insert row, the caret nor the bar, the focus kept`,
      nt.n && nt.inView && !nt.over.row && !nt.over.caret && !nt.over.bar && nt.focus, JSON.stringify(nt));
    await shot(`${f}--02b-notice`, "the keyboard up and a job's notice: the row and the caret clear of it");
    await p.evaluate(() => document.querySelector('.dk-notice button')?.click());     // dismissed by its ×
    await waitFor(() => !document.querySelector('.dk-notice'), null, 5000, 'the notice dismissed');
    await rest('the page after the notice went');
    await measure(`${f}: keyboard up`);
    await shot(`${f}--02-keyboard`, 'the keyboard up: the text and the insert row, the caret at the end');
    // More: a sheet, or on a phone sideways a second row in place of the first (kit item 6)
    await tap('.dk-keybar:not([hidden]) [data-dk=more]');
    await seen(() => !!document.querySelector('.dk-keymore.dk-in, .dk-keybar:not([hidden]) .dk-keybar-more'), null, 5000, 'More opened');
    await rest('More opened');
    const more = await p.evaluate(() => ({sheet: !!document.querySelector('.dk-keymore.dk-in'),
      second: !!document.querySelector('.dk-keybar:not([hidden]) .dk-keybar-more'),
      latex: !!document.querySelector('.dk-keymore.dk-in [data-dk-key=latex], .dk-keybar-more [data-dk-key=latex]'),
      maths: !!document.querySelector('.dk-keymore.dk-in [data-dk-key=maths], .dk-keybar-more [data-dk-key=maths]')}));
    verdict(`${f}: ⋯ More ${f === 'phone-sideways' ? 'puts a second row in place of the first' : 'opens its sheet'}, with LaTeX drawing… and ∑ Maths… (decisions 3, 4)`,
      (f === 'phone-sideways' ? more.second && !more.sheet : more.sheet) && more.latex && more.maths, JSON.stringify(more));
    await shot(`${f}--03-more`, 'More: the rest of the inserts');
    await dev.back();
    const gone = await seen(() => !document.querySelector('.dk-keymore.dk-in') && !document.querySelector('.dk-keybar-more'), null, 5000, 'More closed by back');
    await rest('the row after back');
    verdict(`${f}: back closes More first`, gone);
    await p.evaluate(() => document.activeElement && document.activeElement.blur());
    await kbDown();
    // undo what was typed (it stays a draft otherwise)
    await p.evaluate(() => { const s = document.querySelector('#src'); s.value = __appEdit.saved(); s.dispatchEvent(new Event('input')); });
    await waitFor(() => document.querySelector('#ae-state').textContent === '', null, 5000, 'the state line empty again (the text as saved)');
    await rest('the text as saved');
    // the preview, by the switch on one-at-a-time forms: the same words in view
    if (lay.mode === 'one') {
      await p.evaluate(() => { const L = __appEdit.L; L.toText(30, 0); });
      await rest('the text scrolled to line 30');
      const before = await p.evaluate(() => __appEdit.L.fromText());
      await tap('#ae-switch');
      await seen(() => __appEdit.P.shown() === 'b', null, 5000, 'the preview shown');
      await rest('the preview scrolled to the same words');
      const after = await p.evaluate(() => ({shown: __appEdit.P.shown(), line: __appEdit.L.fromPreview()}));
      verdict(`${f}: Preview shows the preview with the same words at the top (line ${before} → ${after.line})`,
        after.shown === 'b' && Math.abs(after.line - before) <= 6, JSON.stringify({before, after}));
      await measure(`${f}: the preview`);
      await shot(`${f}--04-preview`, 'the preview, the same words in view');
    }
    // a tap on a block: marked, a 48 px ✎ at its corner; the ✎ opens the block's sheet (decision 5)
    await previewDrawn();
    await p.evaluate(() => { const b = [...document.querySelectorAll('#sheet > [data-src-line]')].find(x => /bookshop is a good place/.test(x.textContent)); b.scrollIntoView({block: 'center'}); });
    await rest('the block scrolled to the middle');
    const br = await p.evaluate(() => { const b = [...document.querySelectorAll('#sheet > [data-src-line]')].find(x => /bookshop is a good place/.test(x.textContent));
      const r = b.getBoundingClientRect(); return {x: r.left + 30, y: r.top + 10, line: +b.dataset.srcLine}; });
    await tapAt(br.x, br.y);
    await seen(() => !!document.querySelector('#sheet .dk-picked') && !document.querySelector('#ae-pencil').hidden, null, 5000, 'the block marked, its ✎ shown');
    await rest('the ✎ in its place');
    const pen = await rect('#ae-pencil');
    const marked = await p.evaluate(() => !!document.querySelector('#sheet .dk-picked'));
    verdict(`${f}: a tap marks the block and puts a ✎ of 48 px at its corner (decision 5)`, marked && pen && pen.w >= 47.5 && pen.h >= 47.5, JSON.stringify(pen));
    await shot(`${f}--05-pencil`, 'a tap on a block: marked, its ✎');
    await tapInPlace('#ae-pencil');
    await seen(() => !!document.querySelector('.dk-sheet.dk-in.ae-blocksheet'), null, 5000, "the block's sheet in");
    await rest("the block's sheet in its place");
    verdict(`${f}: the ✎ opens the block's sheet`, await sheetIn('.ae-blocksheet'));
    await measure(`${f}: the block's sheet`);
    await shot(`${f}--06-blocksheet`, "the block's sheet: Go to its text");
    await tap('.ae-blocksheet.dk-in .dk-primary');
    await kbUp();
    const go = await p.evaluate(() => { const s = document.querySelector('#src'); return {focus: document.activeElement === s,
      line: s.value.slice(0, s.selectionStart).split('\n').length - 1, shown: __appEdit.P.shown()}; });
    c = await caret();
    verdict(`${f}: Go to its text — the caret on the block's line, the text in view, the caret above the row`,
      go.focus && go.line === br.line && go.shown === 'a' && caretOk(c), JSON.stringify({go, br: br.line, c}));
    await shot(`${f}--07-its-text`, "the block's text, the keyboard up");
    await p.evaluate(() => document.activeElement && document.activeElement.blur());
    await kbDown();
    // the layout switch: each choice, on this form (decision 2)
    for (const v of ['two', 'stacked', 'one']) {
      await viaMore('ae-m-layout');
      await waitFor(() => document.querySelector('.ae-layoutsheet.dk-in'));
      if (v === 'two') { await measure(`${f}: the layout sheet`); await shot(`${f}--08-layout-sheet`, 'the layout switch'); }
      await tap(`.ae-layoutsheet.dk-in [data-layout=${v}]`);
      await seen(w => __appEdit.P.mode() === w && !document.querySelector('.ae-layoutsheet'), v, 5000, 'the layout ' + v + ', its sheet gone');
      await rest('the panes in the layout ' + v);
      const m = await p.evaluate(() => __appEdit.P.mode());
      verdict(`${f}: Layout → ${v}`, m === v, m);
      if (v !== 'one') { await measure(`${f}: ${v}`); await shot(`${f}--09-layout-${v}`, v === 'two' ? 'side by side' : 'stacked: the preview above the text'); }
      if (v === 'two') {
        // the scroll kept together: the text scrolled to a line, the preview follows to its block
        await p.evaluate(() => { const s = document.querySelector('#src'); __appEdit.L.toText(40, 0.35); s.dispatchEvent(new Event('scroll')); });
        await rest('the preview following the text');
        const t = await p.evaluate(() => ({t: __appEdit.L.fromText(), pv: __appEdit.L.fromPreview()}));
        verdict(`${f}: side by side keeps the scroll together (text at ${t.t}, preview at ${t.pv})`, Math.abs(t.t - t.pv) <= 12, JSON.stringify(t));
      }
    }
    // remembered for this form across a reload
    await viaMore('ae-m-layout'); await waitFor(() => document.querySelector('.ae-layoutsheet.dk-in'));
    await tap('.ae-layoutsheet.dk-in [data-layout=stacked]');
    await waitFor(() => __appEdit.P.mode() === 'stacked' && localStorage.getItem('parseh_editor_layout:' + Devkit.form()) === 'stacked', null, 5000, 'stacked chosen and kept');
    await openEditor(DOC);
    verdict(`${f}: the layout chosen is remembered on the device for this form`, await p.evaluate(() => __appEdit.P.mode()) === 'stacked');
  }
  // one for each form: the phone's choice is not the tablet's
  await turned('phone');
  await p.evaluate(() => localStorage.setItem('parseh_editor_layout:narrow', 'one'));
  await openEditor(DOC);
  await turned('tablet-sideways');
  const both = await p.evaluate(() => __appEdit.P.mode());
  verdict('turned: the tablet sideways takes its own remembered layout (stacked), not the phone\'s', both === 'stacked', both);
  await p.evaluate(() => { Object.keys(localStorage).filter(k => /^parseh_editor_layout:/.test(k)).forEach(k => localStorage.removeItem(k)); });
  await turned('phone');
  await dropDrafts();
}

/* ======================= 2. round trips: typed, wrapped, a picture, a recording, an exercise, saved ======================= */
async function trip() {
  console.log('\nround trips');
  await turned('phone');
  await dropDrafts();
  await openEditor(DOC);
  // a selection in the unmarked Persian line, wrapped by [tl]: the selection and the focus kept across the tap
  const word = 'کتاب را باز کن';
  await p.evaluate(w => { const s = document.querySelector('#src'); const k = s.value.indexOf(w + '. A line typed'); s.focus(); s.setSelectionRange(k, k + w.length); }, word);
  await kbUp();
  await tap('.dk-keybar:not([hidden]) [data-dk-key=tl]');
  await seen(() => document.querySelector('#src').value.includes('[کتاب را باز کن]{tl}. A line typed'), null, 5000, 'the selection wrapped');
  await rest('the text after the wrap');
  const wrapped = await p.evaluate(() => { const s = document.querySelector('#src'); return {has: s.value.includes('[کتاب را باز کن]{tl}. A line typed'), focus: document.activeElement === s}; });
  const c = await caret();
  verdict('[tl] wraps the selection: [کتاب را باز کن]{tl}, the keyboard still up, the caret above the row', wrapped.has && wrapped.focus && caretOk(c), JSON.stringify({wrapped, c}));
  await shot('phone--10-wrapped', 'a selection wrapped by [tl]');
  // typed text, a footnote
  await caretAt(-1);
  await p.keyboard.insertText('\n\nWritten on the phone: a new paragraph.');
  await tap('.dk-keybar:not([hidden]) [data-dk-key=note]');
  await waitFor(() => document.querySelector('.dk-dialog.dk-in input, .dk-sheet.dk-in input, .dk-in input'));
  await p.keyboard.insertText('A note typed on the device.');
  await p.evaluate(() => { const b = [...document.querySelectorAll('.dk-in .dk-primary')].pop(); b.click(); });
  await seen(() => /\[\^n1\]: A note typed on the device\./.test(document.querySelector('#src').value), null, 5000, 'the note written');
  await rest('the dialog gone');
  verdict('[^] asks the note in a kit dialog and writes its mark and its text', await p.evaluate(() => /\[\^n1\]/.test(document.querySelector('#src').value) && /\[\^n1\]: A note typed on the device\./.test(document.querySelector('#src').value)));
  await p.evaluate(() => document.activeElement && document.activeElement.blur());
  await kbDown();
  // a picture, through the device's chooser, at the cursor
  await caretAt(-1);
  await p.evaluate(() => document.activeElement.blur());
  dev.queueFiles([PNG]);
  await viaMore('ae-m-add');
  await waitFor(() => document.querySelector('.ae-addsheet.dk-in'));
  await measure('phone: ＋ Add at the cursor');
  await shot('phone--11-add', '＋ Add at the cursor');
  await tap('#ae-a-picture');
  const pic = await waitFor(() => (/!\[[^\]]*\]\(images\/[^)]+\)/.exec(document.querySelector('#src').value) || [])[0], null, 15000, 'the picture in the text');
  verdict('a picture chosen on the device is copied in and written at the cursor', /\(images\/[^)]+\)$/.test(pic), pic);
  // a recording, by the fake microphone
  await viaMore('ae-m-add'); await waitFor(() => document.querySelector('.ae-addsheet.dk-in'));
  await tap('#ae-a-record');
  await waitFor(() => document.querySelector('.dk-recorder.dk-in'));
  await shot('phone--12-recorder', 'the recorder');
  await tap('[data-dk=rec]');
  // a recording of a second and more: the recorder recording, its clock past 0:01
  await waitFor(() => document.querySelector('.dk-recorder[data-rec=recording]') && /^0:0[1-9]|^0:[1-5]\d|^[1-9]/.test(document.querySelector('.dk-recorder .dk-rec-time').textContent),
    null, 15000, 'a second recorded');
  await tap('[data-dk=rec]');
  await waitFor(() => document.querySelector('.dk-recorder[data-rec=recorded]'));
  await tap('[data-dk=use]');
  const rec = await waitFor(() => (/\]\(audio\/[^)]+\)/.exec(document.querySelector('#src').value) || [])[0], null, 15000, 'the recording in the text');
  verdict('a recording made with the microphone is copied in and written at the cursor', /\(audio\/[^)]+\)$/.test(rec), rec);
  // an exercise through 3C's form: Paste, a single-choice exercise
  await viaMore('ae-m-add'); await waitFor(() => document.querySelector('.ae-addsheet.dk-in'));
  await tap('#ae-a-exercise');
  await waitFor(() => document.querySelector('.exa-pickersheet.dk-in'), null, 10000, "3C's picker");
  await shot('phone--13-picker', "Add an exercise: 3C's picker");
  await tap('.exa-pickersheet.dk-in #exa-paste');
  await waitFor(() => document.querySelector('.dk-in textarea'));
  await p.evaluate(t => { const a = [...document.querySelectorAll('.dk-in textarea')].pop(); a.value = t; a.dispatchEvent(new Event('input', {bubbles: true})); },
    ':::exercise single-choice\nprompt: Which one is a shop?\n- [x] a bookshop on the phone\n- [ ] a cloud\n:::');
  await p.evaluate(() => { const b = [...document.querySelectorAll('.dk-in .dk-primary')].pop(); b.click(); });
  await waitFor(() => document.querySelector('.exa-sheet.dk-in'), null, 10000, 'the form');
  await rest("3C's form in its place");
  await shot('phone--14-form', "3C's form, the exercise pasted");
  await p.evaluate(() => document.querySelector('.exa-sheet.dk-in .exa-save').click());
  const ex = await waitFor(() => (/^.*a bookshop on the phone.*$/m.exec(document.querySelector('#src').value) || [])[0], null, 10000, 'the exercise in the text');
  verdict("an exercise added through 3C's form is written into the text", /a bookshop on the phone/.test(ex), ex);
  // the form's sheets gone before Save is tapped (a sheet still there is what the tap below refuses, naming it)
  await seen(() => !document.querySelector('.dk-sheet, .dk-scrim'), null, 5000, 'the form gone');
  // saved: everything in the document's file
  if (Deno.env.get('ED_DEBUG')) { await p.screenshot({path: Deno.env.get('ED_DEBUG') + '/before-save.png'});
    console.log('DEBUG', await p.evaluate(() => JSON.stringify({sheets: [...document.querySelectorAll('.dk-sheet, .dk-scrim, [class*=scrim]')].map(x => x.className + '/' + getComputedStyle(x).display + '/' + getComputedStyle(x).opacity), ins: [...document.querySelectorAll('.dk-in')].map(x => x.className), toast: (document.querySelector('#toast')||{}).textContent}))); }
  await tap('#ae-save');
  if (Deno.env.get('ED_DEBUG')) { await seen(() => /Saved/.test(document.querySelector('#ae-state').textContent), null, 10000, 'Saved'); await p.screenshot({path: Deno.env.get('ED_DEBUG') + '/after-save.png'});
    console.log('DEBUG', await p.evaluate(() => JSON.stringify({ins: [...document.querySelectorAll('.dk-in')].map(x => x.className + ':' + x.textContent.slice(0, 200)), st: document.querySelector('#ae-state').textContent, toast: (document.querySelector('#toast')||{}).textContent, modal: (document.querySelector('#modal-root')||{}).textContent.slice(0, 300)}))); }
  const said = await waitFor(() => /Saved/.test(document.querySelector('#ae-state').textContent), null, 10000, 'Saved')
    .catch(async () => console.log('  (the page said: ' + await p.evaluate(() => document.querySelector('#ae-state').textContent + ' | ' +
      (document.querySelector('#toast') || {}).textContent + ' | ' + [...document.querySelectorAll('.dk-in')].map(x => x.textContent.slice(0, 120)).join(' / ')) + ')'));
  verdict('Save: the state line says Saved', !!said);
  // the draft cleared by the save (a DELETE the page sends after the answer)
  await seenHere(async () => !((await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + DOC))).json || {}).draft, 'the draft cleared after the save');
  const file = await fileOf(DOC);
  verdict('saved: the wrap, the typing, the note, the picture, the recording and the exercise are in the file',
    file.includes('[کتاب را باز کن]{tl}') && file.includes('Written on the phone') && /\[\^n1\]: A note typed/.test(file) &&
    /\(images\/[^)]+\)/.test(file) && /\(audio\/[^)]+\)/.test(file) && file.includes('a bookshop on the phone'), file.slice(-700));
  const d = (await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + DOC))).json;
  verdict('saved: the draft is gone', !(d && d.draft), JSON.stringify(d));
  // Title and languages: the header written by the sheet (decision 7), the document renamed at the save
  await tap('#ae-title');
  await waitFor(() => document.querySelector('.ae-titlesheet.dk-in #ae-t-target option'));
  await measure('phone: Title and languages');
  await shot('phone--15-title', 'Title and languages');
  await p.evaluate(() => { const i = document.querySelector('#ae-t-title'); i.value = 'Persian at the bookstall'; });
  await tap('.ae-titlesheet.dk-in .dk-primary');
  await seen(() => /^title: Persian at the bookstall$/m.test(document.querySelector('#src').value) && !document.querySelector('.ae-titlesheet'), null, 5000, 'the header written, the sheet gone');
  verdict('Title and languages writes the header line in the text', await p.evaluate(() => /^title: Persian at the bookstall$/m.test(document.querySelector('#src').value)));
  await tap('#ae-save');
  await seenHere(async () => JSON.stringify((await get('/studio/api/docs')).json).includes('Persian at the bookstall'), 'the renamed document in the library');
  const docs = (await get('/studio/api/docs')).json;
  const list = Array.isArray(docs) ? docs : (docs && (docs.docs || docs.documents)) || [];
  verdict('saved: the document is renamed (its title in the library)', JSON.stringify(list).includes('Persian at the bookstall'), JSON.stringify(list).slice(0, 300));
  // a name in use: the kit's dialog, one field, Save under this name
  await newDoc('---\ntitle: A taken name\nlang: en\ntarget: fa\n---\n\nAnother.\n');
  await p.evaluate(() => { const s = document.querySelector('#src'); s.value = s.value.replace(/^title: .*$/m, 'title: A taken name'); s.dispatchEvent(new Event('input')); });
  await tap('#ae-save');
  await waitFor(() => [...document.querySelectorAll('.dk-in')].some(x => /already in use/.test(x.textContent)), null, 10000, 'the kit dialog');
  await shot('phone--16-name-taken', 'a name in use: the kit dialog');
  await p.evaluate(() => { const i = [...document.querySelectorAll('.dk-in input')].pop(); i.value = 'A free name'; });
  await p.evaluate(() => { const b = [...document.querySelectorAll('.dk-in .dk-primary')].pop(); b.click(); });
  await seenHere(async () => JSON.stringify((await get('/studio/api/docs')).json).includes('A free name'), 'saved under the free name');
  const list2 = JSON.stringify((await get('/studio/api/docs')).json);
  verdict('a name in use: answered in the kit dialog, saved under the new name', list2.includes('A free name'), list2.slice(0, 300));
  // decisions 3 and 4: the LaTeX drawing sheet and the maths sheet from the row's More
  for (const [key, sel, name] of [['latex', '.latex-overlay', 'the LaTeX drawing sheet (decision 3)'], ['maths', '.math-overlay', 'the maths sheet (decision 4)']]) {
    await caretAt(-1); await kbUp();
    await tap('.dk-keybar:not([hidden]) [data-dk=more]');
    await waitFor(() => document.querySelector('.dk-keymore.dk-in'), null, 15000, 'the More sheet in');
    await tap(`.dk-keymore.dk-in [data-dk-key=${key}]`);
    const open = await seen(s2 => !!document.querySelector(s2), sel, 8000, name);
    if (!open && Deno.env.get('ED_DEBUG')) console.log('DEBUG', await p.evaluate(() => JSON.stringify({ins: [...document.querySelectorAll('.dk-in')].map(x => x.className),
      modal: document.querySelector('#modal-root').innerHTML.slice(0, 200), ovs: [...document.querySelectorAll('[class*=overlay]')].map(x => x.className), toast: (document.querySelector('#toast') || {}).textContent})));
    await kbDown();
    verdict('More → ' + name + ' opens', !!open);
    await shot(`phone--17-${key}`, name);
    await dev.back();
    await seen(s2 => !document.querySelector(s2), sel, 5000, name + ' closed by back');
    await rest('the editor after back');
    verdict('back closes ' + name, await p.evaluate(s2 => !document.querySelector(s2), sel));
  }
  // the word cloud by a tap on a word of the language being learnt
  await tap('#ae-switch');
  await waitFor(() => __appEdit.P.shown() === 'b', null, 5000, 'the preview shown');
  await rest('the preview shown');
  await p.evaluate(() => { const w = document.querySelector('#sheet .fa[data-fa]'); w.id = 'ed-word'; w.scrollIntoView({block: 'center'}); });
  await rest('the word scrolled to the middle');
  await tap('#ed-word');
  await seen(() => { const c = document.querySelector('.fapal'); return !!c && getComputedStyle(c).display !== 'none' && !!document.querySelector('#sheet .dk-picked'); },
    null, 5000, 'the cloud open, the block marked');
  const cloud = await p.evaluate(() => { const c = document.querySelector('.fapal'); return !!c && getComputedStyle(c).display !== 'none'; });
  verdict('a tap on a word opens its cloud (the computer\'s hover), and marks its block', cloud && await p.evaluate(() => !!document.querySelector('#sheet .dk-picked')));
  await shot('phone--18-cloud', 'a tap on a word: its cloud');
  // each back closes the newest thing open (the cloud, the mark, the preview): what it closed, waited for
  for (const n of [1, 2]) {
    const w = await watch(backState, 'what is open in the editor');
    await dev.back();
    await w.changed({ms: 5000});
    await rest('the editor after back ' + n);
  }
  // Generate with an LLM: the answer pasted, checked by the server's parser, put at the cursor; a wrong one refused
  await caretAt(-1); await p.evaluate(() => document.activeElement.blur());
  await viaMore('ae-m-add'); await waitFor(() => document.querySelector('.ae-addsheet.dk-in'));
  await tap('#ae-a-llm');
  await waitFor(() => document.querySelector('.ae-llmsheet.dk-in #ae-llm-answer'));
  await shot('phone--19-llm', 'Exercises by an LLM: the prompt copied, the answer pasted');
  await p.evaluate(() => { const a = document.querySelector('#ae-llm-answer'); a.value = 'Here are no exercises at all.'; a.dispatchEvent(new Event('input')); });
  await tap('.ae-llmsheet.dk-in .dk-sheet-foot .dk-primary');
  // the answer is sent to the server's parser (/api/preview) and refused there: the sheet says so
  await seen(() => !document.querySelector('#ae-llm-wrong').hidden && /Copy what was wrong/.test(document.querySelector('#ae-llm-wrong').textContent), null, 10000, 'the answer refused');
  verdict('a chatbot answer with no exercise is refused, with Copy what was wrong', await p.evaluate(() => !document.querySelector('#ae-llm-wrong').hidden &&
    /Copy what was wrong/.test(document.querySelector('#ae-llm-wrong').textContent)));
  await p.evaluate(() => { const a = document.querySelector('#ae-llm-answer'); a.value = ':::exercise single-choice\nprompt: A bookshop sells books.\n- [x] yes\n- [ ] no\n:::'; a.dispatchEvent(new Event('input')); });
  await tap('.ae-llmsheet.dk-in .dk-sheet-foot .dk-primary');
  await seen(() => /A bookshop sells books\./.test(document.querySelector('#src').value), null, 10000, 'the exercises at the cursor');
  verdict('the chatbot\'s exercises go in at the cursor', await p.evaluate(() => /A bookshop sells books\./.test(document.querySelector('#src').value)));
  await dropDrafts();
}

/* ======================= 3. the draft: a reload, a server restart, back keeps it, the cards ======================= */
async function draft() {
  console.log('\nthe draft');
  await turned('phone');
  await dropDrafts();
  await openEditor(DOC);
  await caretAt(-1);
  await p.keyboard.insertText('\nKept as a draft.');
  // the draft written as it is typed (600 ms after the last key, lib/devkit.js draft): read on the server
  await seenHere(async () => /Kept as a draft\./.test((((await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + DOC))).json || {}).draft || {value: {}}).value.text || ''),
    'the draft on the server as typed');
  // AS TYPED: on the server before the page is left at all (a kill has no pagehide to send it then)
  const typed = ((await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + DOC))).json || {}).draft;
  verdict('the draft is on the server as it is typed, before any leaving', !!typed && /Kept as a draft\./.test(typed.value.text), JSON.stringify(typed).slice(0, 200));
  await p.reload();
  await waitFor(() => window.__appEdit, null, 15000, 'the editor after the reload');
  const back1 = await seen(() => /Kept as a draft\./.test(document.querySelector('#src').value) && document.querySelector('#ae-state').textContent, null, 10000, 'the draft back');
  verdict('the draft is back after a reload, and said so', /changes not yet saved are back/i.test(back1), back1);
  await shot('phone--17-draft-back', 'the draft back after a reload');
  await dev.restartServer(); await p.reload();
  await waitFor(() => window.__appEdit, null, 20000, 'the editor after the restart');
  const back2 = await seen(() => /Kept as a draft\./.test(document.querySelector('#src').value), null, 10000, 'the draft after a restart');
  verdict('the draft is back after a server restart', !!back2);
  // sent to the background mid-typing: the draft goes up at once
  await caretAt(-1); await p.keyboard.insertText(' And more.');
  await dev.background();
  // sent AT ONCE on the hiding (lib/devkit.js draft, onHidden), read on the server: within 400 ms, as before -- under
  // the 600 ms after the last key at which the typing's own write would have brought it anyway
  await seenHere(async () => /And more\./.test((((await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + DOC))).json || {}).draft || {value: {}}).value.text || ''),
    'the draft sent on the hiding', 400);
  const bg = ((await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + DOC))).json || {}).draft;
  verdict('sent to the background mid-typing: what was typed is on the server at once', !!bg && /And more\./.test(bg.value.text), JSON.stringify(bg).slice(0, 200));
  await dev.resume();
  await waitFor(() => document.visibilityState === 'visible', null, 5000, 'the page in the foreground again');
  // back leaves at once (decision 6); the document page says Changes not saved yet
  await dev.open('/studio/doc/' + DOC);
  await openEditor(DOC);
  await tap('#ae-back');
  await waitFor(() => location.pathname === '/studio/doc/' + document.body.dataset.docId && !/\/edit$/.test(location.pathname), null, 10000, 'the document page');
  const card = await seen(() => { const c = document.querySelector('.dk-unsaved'); return c && c.textContent; }, null, 10000, 'the card');
  verdict('back leaves at once; the document page says "Changes not saved yet · kept …" (decision 6)', /Changes not saved yet · kept/.test(card), card);
  await measure('phone: the document page with the card');
  await shot('phone--18-doc-card', 'the document page: Changes not saved yet');
  verdict('the document page has ✎ Edit in its bar', !!(await rect('.dk-docedit')));
  // the shelf too
  await dev.open('/studio/');
  const shelf = await seen(() => { const c = document.querySelector('.dk-unsaved'); return c && c.textContent; }, null, 10000, 'the shelf card');
  verdict('the documents shelf shows the card too, with the title', /bookstall|bookshop|free name/i.test(shelf) && /Changes not saved yet/.test(shelf), shelf);
  await shot('phone--19-shelf-card', 'the documents shelf: Changes not saved yet');
  // Continue → the editor with the draft
  await tap('.dk-unsaved .dk-primary');
  await seen(() => /\/edit$/.test(location.pathname) && window.__appEdit && /Kept as a draft\./.test(document.querySelector('#src').value), null, 15000, 'Continue');
  verdict('Continue opens the editor with the draft', /\/edit$/.test(new URL(p.url()).pathname));
  // Save them, from the document page
  await dev.open('/studio/doc/' + DOC);
  await waitFor(() => document.querySelector('.dk-unsaved'), null, 10000, 'the card on the document page');
  await tap('.dk-unsaved button:nth-child(2)');
  // the draft written into the file and dropped on the server (then the page reloads itself)
  await seenHere(async () => (await fileOf(DOC)).includes('Kept as a draft.') && !((await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + DOC))).json || {}).draft,
    'the draft saved into the file and dropped', 10000);
  verdict('Save them writes the draft into the file and drops it', (await fileOf(DOC)).includes('Kept as a draft.') &&
    !((await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + DOC))).json || {}).draft);
  // Throw them away
  await openEditor(DOC);
  await caretAt(-1); await p.keyboard.insertText('\nTo be thrown away.');
  await seenHere(async () => /To be thrown away/.test((((await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + DOC))).json || {}).draft || {value: {}}).value.text || ''),
    'the draft to be thrown away on the server');
  await p.evaluate(() => document.activeElement.blur());
  await tap('#ae-back');
  await waitFor(() => document.querySelector('.dk-unsaved'), null, 10000, 'the card');
  await tap('.dk-unsaved button:nth-child(3)');
  await waitFor(() => document.querySelector('.dk-in .dk-primary'), null, 15000, 'the question');
  await p.evaluate(() => [...document.querySelectorAll('.dk-in .dk-primary')].pop().click());
  // the draft deleted, then the card taken away (lib/devkit.js unsaved)
  await seen(() => !document.querySelector('.dk-unsaved'), null, 8000, 'the card gone');
  verdict('Throw them away drops the draft; the file is as saved', !(await p.evaluate(() => !!document.querySelector('.dk-unsaved'))) &&
    !(await fileOf(DOC)).includes('To be thrown away'));
  await dropDrafts();
}

/* ======================= 4. the back order ======================= */
async function backOrder() {
  console.log('\nthe back order');
  await turned('phone');
  await dev.open('/studio/doc/' + DOC);
  await openEditor(DOC);
  await tap('#ae-switch');
  await waitFor(() => __appEdit.P.shown() === 'b', null, 5000, 'the preview shown');
  await previewDrawn();
  const br = await p.evaluate(() => { const b = [...document.querySelectorAll('#sheet > [data-src-line]')][3]; b.scrollIntoView({block: 'center'});
    const r = b.getBoundingClientRect(); return {x: r.left + 20, y: r.top + 8}; });
  await rest('the block scrolled to the middle');
  // the tap's own wait: the block marked (the order below needs it there); the ✎ in its place
  await tapAt(br.x, br.y);
  await seen(() => !!document.querySelector('.dk-picked'), null, 5000, 'the block marked');
  await rest('the ✎ in its place');
  await tap('#ae-more'); await waitFor(() => document.querySelector('.ae-moresheet.dk-in'), null, 15000, 'the ⋯ sheet in');
  // after each back, what it closed: the step is read once what was open has changed (a back that closed nothing
  // answers its timeout here, and the check below is the red, with every step it read)
  const backed = async () => { const w = await watch(backState, 'what is open in the editor'); await dev.back();
                               try { await w.changed({ms: 5000}); } catch (_) { /* the check below */ }
                               await rest('the editor after back'); };
  const steps = [];
  await backed();
  steps.push(await p.evaluate(() => ({sheet: !!document.querySelector('.ae-moresheet.dk-in'), mark: !!document.querySelector('.dk-picked'), shown: __appEdit.P.shown()})));
  await backed();
  steps.push(await p.evaluate(() => ({mark: !!document.querySelector('.dk-picked'), shown: __appEdit.P.shown()})));
  await backed();
  steps.push(await p.evaluate(() => ({shown: __appEdit.P.shown(), path: location.pathname})));
  await dev.back();
  // leaving: the editor's address gone (the document page loading)
  await seenHere(() => !/\/edit$/.test(new URL(p.url()).pathname), 'the editor left', 10000);
  const left = new URL(p.url()).pathname;
  verdict('back, in order: the sheet → the ✎ mark → the preview back to the text → leaving the editor',
    !steps[0].sheet && steps[0].mark && steps[0].shown === 'b' && !steps[1].mark && steps[1].shown === 'b' &&
    steps[2].shown === 'a' && /\/edit$/.test(steps[2].path) && !/\/edit$/.test(left), JSON.stringify({steps, left}));
}

/* ======================= 5. a note in a book's seam (decision 8) ======================= */
async function note() {
  console.log('\na note in a seam');
  await turned('phone');
  const readers = dev.seeded.readers || [];
  const reader = (Array.isArray(readers) ? readers : Object.values(readers)).map(r => typeof r === 'string' ? r : r.url || r.path)
    .find(r => /english|mini-en/.test(r)) || '';
  if (!verdict('a built reader in the seeded tree', !!reader, JSON.stringify(readers).slice(0, 300))) return;
  await dev.open(reader);
  // 3E's decision 6: the seams' + shows only in the page's edit mode (lib/appmedia.js), entered by the ✎ in its bar
  await waitFor(() => window.ParsehAppMedia && ParsehAppMedia.ready && document.querySelector('#am-edit'), null, 20000, 'the edit switch');
  await tap('#am-edit');
  await waitFor(() => document.querySelectorAll('.gap .plus').length > 2, null, 20000, 'the seams');
  const plus = await p.evaluate(() => { const g = [...document.querySelectorAll('.gap .plus')][2]; g.id = 'ed-plus'; g.scrollIntoView({block: 'center'});
    const r = g.getBoundingClientRect(); return {w: r.width, h: r.height, display: getComputedStyle(g).display}; });
  await rest('the seam scrolled to the middle');
  verdict("the seam's + is there in the edit mode", plus.w > 0 && plus.display !== 'none', JSON.stringify(plus));
  const seamTop = (await rect('#ed-plus')).top;
  const scrollWas = await p.evaluate(() => scrollY);
  await shot('phone--20-reader-seam', "a book's seam with its + (app mode)");
  await tap('#ed-plus');
  await waitFor(() => /\/notes\/doc\/[^/]+\/edit$/.test(location.pathname) && window.__appEdit, null, 20000, 'the note editor as a page');
  verdict('the note opens in the editor as a page of its own, full screen (decision 8)', /\/notes\/doc\/[^/]+\/edit$/.test(new URL(p.url()).pathname));
  await measure('phone: a note in the editor');
  await shot('phone--21-note-editor', 'a note in a seam, in the editor');
  const noteAdd = await p.evaluate(() => [...document.querySelectorAll('.ae-sec')].map(x => x.textContent));
  await caretAt(-1);
  await p.keyboard.insertText('\nA note written on the device.');
  await p.evaluate(() => document.activeElement.blur());
  await tap('#ae-save');
  await seen(() => /Saved/.test(document.querySelector('#ae-state').textContent), null, 10000, 'the note saved');
  const noteUrl = new URL(p.url()).pathname.replace(/\/edit$/, '');
  const marks = (await get(noteUrl.replace(/\/doc\/[^/]+$/, '') + '/api/marks')).json || {};
  const id = noteUrl.split('/').pop();
  const saved = (await get(noteUrl.replace(/\/doc\/[^/]+$/, '') + '/api/docs/' + id)).json || {};
  verdict('the note is saved with what was typed', /A note written on the device\./.test(saved.markdown || ''), JSON.stringify(saved).slice(0, 300));
  verdict('the note is one of the book\'s', JSON.stringify(marks).includes(id));
  await tap('#ae-back');
  await waitFor(() => /\/reader\/$/.test(location.pathname), null, 20000, 'the reader again');
  // the reader puts its scroll back itself (lib/devkit.js, up keeps its place: at load, when the fonts are in, and
  // 600 ms after): waited for until it is there, then until it stands still
  await waitFor(() => document.readyState === 'complete' && document.fonts.status === 'loaded', null, 20000, 'the reader loaded');
  await seen(y => Math.abs(scrollY - y) < 120, scrollWas, 8000, 'the reader scrolled back to the seam');
  await rest('the reader scrolled back', 700);
  const again = await p.evaluate(() => scrollY);
  verdict('← returns to the reader at the same seam (scrolled ' + scrollWas + ' → ' + again + ')', Math.abs(again - scrollWas) < 120, String(again));
  void seamTop; void noteAdd;
}

/* ======================= 5b. fix B: the PDF and drawings with no partner, a long draft, undo, the face ======================= */
async function fixB() {
  console.log('\nfix B: no partner, a draft over 2 MB, undo across a kill, the face, spelling');
  await turned('phone');
  await dropDrafts();
  // NO COMPUTER PAIRED: no PDF button, a sentence; a drawing's frame with no button (4B's rule)
  const drawn = await newDoc('---\ntitle: Undrawn here\nlang: en\n---\n# Undrawn here\n\nOne.\n\nTwo.\n\nThree.\n\n::::latex\n\\fbox{fix B, no partner}\n::::\n');
  await openEditor(drawn);
  await tap('#ae-more'); await waitFor(() => document.querySelector('.ae-moresheet.dk-in'), null, 15000, 'the ⋯ sheet in');
  const more = await p.evaluate(() => ({pdf: !!document.querySelector('#ae-m-pdf'), said: (document.querySelector('.ae-nopdf') || {}).textContent || ''}));
  verdict('no computer paired: ⋯ has no PDF button, and says why in words', !more.pdf && /PDF needs LaTeX, and no computer is paired/.test(more.said), JSON.stringify(more));
  await dev.back();
  await waitFor(() => !document.querySelector('.ae-moresheet'), null, 5000, 'the ⋯ sheet gone');
  await tap('#ae-switch');
  // the frame drawn, and the preview at rest: a button to send it would be put there by static/latexlend.js, which
  // the editor loads only when a computer is paired (appedit.js, `if (partner)`); none is
  await seen(() => document.querySelector('#sheet .latex-fail'), null, 15000, 'the frame');
  await rest('the preview with its frame');
  verdict('… and the preview\'s drawing frame has no button to send it', await p.evaluate(() => !!document.querySelector('#sheet .latex-fail') && !document.querySelector('#sheet [data-latex-lend]')));
  await tap('#ae-switch');

  // UNDO ACROSS A KILL: two steps typed, the app killed, ↺ takes the last one back
  await dropDrafts();
  await openEditor(DOC);
  await caretAt(-1); await p.keyboard.insertText(' UNDOA');
  // two steps of the history: the editor merges keys typed within 700 ms of its last step into that step
  // (static/editor.js pushHistory, `now - hist.last < 700`); the time of the last step is not on the page
  await sleep(800);   // unreadable state: the editor's hist.last (when its last step was taken) is private
  await caretAt(-1); await p.keyboard.insertText(' UNDOB');
  // the draft on the server with the text and its history, as the kill will find it
  await seenHere(async () => { const v = ((((await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + DOC))).json || {}).draft) || {}).value || {};
                               return /UNDOB/.test(v.text || '') && v.undo && v.undo.steps.length >= 3; },
    'the draft with UNDOB and its history on the server', 10000);
  await dev.killBySystem();
  await seen(() => window.__appEdit && /UNDOB/.test(document.querySelector('#src').value), null, 20000, 'the draft back');
  await rest('the draft put back');
  await p.evaluate(() => window.ParsehEditor.undo());
  const undone = await p.evaluate(() => document.querySelector('#src').value);
  verdict('after a kill, undo takes back the last step typed before it (the history kept with the draft)', /UNDOA/.test(undone) && !/UNDOB/.test(undone), undone.slice(-60));
  await p.evaluate(() => window.ParsehEditor.redo());
  verdict('… and redo puts it back', await p.evaluate(() => /UNDOB/.test(document.querySelector('#src').value)));
  await dropDrafts();

  // A DRAFT OVER 2 MB: what changed is kept (it was refused without a word); when even that is too long, it is said
  const line = 'A long line of a book-length note, written out to make the document longer than a draft holds. ';
  const big = '---\ntitle: A very long note\nlang: en\n---\n# Long\n\n' + (line.repeat(12) + '\n\n').repeat(2300);
  const bigId = await newDoc(big);
  verdict('a document of ' + (big.length / 1e6).toFixed(1) + ' MB is made', !!bigId);
  await dev.open('/studio/doc/' + bigId + '/edit');
  await waitFor(() => window.__appEdit && document.querySelector('#src').value.length > 2e6, null, 40000, 'the long text');
  await caretAt(-1); await p.keyboard.insertText(' LONGEND');
  let lv = {};
  // a long text: its draft is made a little later (read on the server for up to 30 s, as before)
  await seenHere(async () => {
    lv = (((await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + bigId))).json || {}).draft || {}).value || {};
    return lv.patch || lv.text;
  }, 'the long draft on the server', 30000);
  verdict('a text over 2 MB: its draft is kept as what changed (' + JSON.stringify(lv.patch ? {mid: lv.patch.mid} : Object.keys(lv)).slice(0, 80) + ')',
        !!lv.patch && /LONGEND/.test(lv.patch.mid) && lv.text === undefined);
  await dev.killBySystem();
  const lb = await seen(() => window.__appEdit && /LONGEND\s*$/.test(document.querySelector('#src').value) && document.querySelector('#ae-state').textContent, null, 40000, 'the long draft back');
  verdict('… and after a kill the long text comes back with the change, said so', /back/.test(lb), lb);
  await p.evaluate(t => window.ParsehEditor.setSource(t), big.replace(/A long line/g, 'Another long line') + 'x');
  // (its timeout answers with what the state line says instead, for the check below)
  const said = await waitFor(() => /too long/.test(document.querySelector('#ae-state').textContent) && document.querySelector('#ae-state').textContent, null, 20000, 'too long said')
    .catch(() => p.evaluate(() => document.querySelector('#ae-state').textContent));
  verdict('changes too long to keep: the page says so (save to keep it)', /too long to keep as you type/.test(said), said);
  await p.evaluate(() => { window.__appEdit.saved && 0; });
  await dropDrafts();

  // THE FACE: a source written right to left takes the language's face (the field's monospace had taken its place)
  const fa = await newDoc('---\ntitle: Persian face\nlang: fa\ntarget: fa\n---\n\nسلام دنیا، این یک متن است.\n\nدو.\n\nسه.\n\nچهار.\n');
  await openEditor(fa);
  const face = await p.evaluate(() => {
    const s = document.querySelector('#src');
    const w = font => { const c = document.createElement('canvas').getContext('2d'); c.font = font; return c.measureText('سلام دنیا، این یک متن است').width; };
    const cs = getComputedStyle(s);
    const own = getComputedStyle(document.documentElement).getPropertyValue('--tl-font-fa').trim();
    return {dir: s.dir, face: s.dataset.face || '', used: w(cs.fontSize + ' ' + cs.fontFamily), want: w(cs.fontSize + ' ' + own), family: cs.fontFamily};
  });
  verdict('a right-to-left source is drawn in the language\'s face (as measured: ' + Math.round(face.used) + ' = ' + Math.round(face.want) + ' px)',
        face.dir === 'rtl' && face.face === 'fa' && Math.abs(face.used - face.want) < 0.5, JSON.stringify(face));
  // SPELLING: off for the markup; a switch in ⋯ turns it on, remembered on this device
  verdict('spelling suggestions are off at first', await p.evaluate(() => document.querySelector('#src').spellcheck === false));
  await tap('#ae-more'); await waitFor(() => document.querySelector('.ae-moresheet.dk-in'), null, 15000, 'the ⋯ sheet in');
  await tap('#ae-m-spell');
  await waitFor(() => localStorage.getItem('parseh_editor_spelling') === '1', null, 5000, 'spelling on, kept on the device');
  await p.reload(); await waitFor(() => window.__appEdit, null, 15000, 'the editor after the reload');
  verdict('⋯ Spelling suggestions: on, and kept after a reload', await p.evaluate(() => document.querySelector('#src').spellcheck === true &&
        document.querySelector('#src').getAttribute('autocorrect') === 'on'));
  await p.evaluate(() => window.__appEdit.spelling(false));
  await dropDrafts();
}

/* ======================= 7. the independent review's lane H (F1, F2, F3, F5; the owner's decision 8) ======================= */
// where a run of the source's text is drawn: a copy of the field with the field's own computed style (direction,
// unicode-bidi, alignment, font, width), the run's box measured in it -- a textarea gives no box for a run of its text
const runAt = needle => p.evaluate(n => {
  const s = document.querySelector('#src'), cs = getComputedStyle(s);
  const m = document.createElement('div');
  for (const k of ['direction', 'unicodeBidi', 'textAlign', 'font', 'lineHeight', 'paddingLeft', 'paddingRight', 'letterSpacing'])
    m.style[k] = cs[k];
  Object.assign(m.style, {position: 'absolute', left: '0', top: '0', visibility: 'hidden', whiteSpace: 'pre-wrap',
    width: s.clientWidth + 'px', boxSizing: 'border-box', overflowWrap: 'break-word'});
  m.textContent = s.value; document.body.appendChild(m);
  const i = s.value.indexOf(n), r = document.createRange();
  r.setStart(m.firstChild, i); r.setEnd(m.firstChild, i + n.length);
  const b = r.getBoundingClientRect(), w = m.getBoundingClientRect().width; m.remove();
  return {left: Math.round(b.left), right: Math.round(w - b.right), bidi: cs.unicodeBidi, dir: s.dir};
}, needle);
function contrastIn() {
  const rgb = t => t.match(/[\d.]+/g).map(Number);
  const lum = c => { const a = c.slice(0, 3).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
    return 0.2126 * a[0] + 0.7152 * a[1] + 0.0722 * a[2]; };
  const bgOf = e => { for (let n = e; n; n = n.parentElement) { const c = rgb(getComputedStyle(n).backgroundColor); if (c.length < 4 || c[3] > 0.5) return c; } return [255, 255, 255]; };
  const cr = e => { const a = lum(rgb(getComputedStyle(e).color)), b = lum(bgOf(e)); return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05); };
  const out = {theme: document.body.dataset.theme || 'light', page: lum(rgb(getComputedStyle(document.body).backgroundColor)),
               field: lum(bgOf(document.querySelector('#src')))};
  for (const [k, sel] of [['text', '#src'], ['title', '#ae-title'], ['word', '.dk-keybar:not([hidden]) .dk-key-word'],
                          ['glyph', '.dk-keybar:not([hidden]) .dk-key-glyph'], ['key', '.dk-keybar:not([hidden]) .dk-btn']]) {
    const e = [...document.querySelectorAll(sel)].find(x => x.getClientRects().length);
    out[k] = e ? +cr(e).toFixed(2) : null;
  }
  out.keyBg = lum(bgOf(document.querySelector('.dk-keybar') || document.body));
  return out;
}
async function reviewH() {
  console.log('\nthe review, lane H: each line its own way, the theme, words under the glyphs, "Preview"');
  await turned('phone');
  await dropDrafts();
  const faMd = '---\ntitle: سلام، از نو\nlang: fa\n---\n\n# سلام و احوالپرسی\n\n[سلام! حال شما چطور است؟]{tl}\n\nیک.\n\nدو.\n\n' +
               ':::exercise single-choice\nprompt: What does [ممنون]{tl} mean?\n- [x] thank you\n- [ ] hello\n:::\n';
  const fa = await newDoc(faMd);
  await p.evaluate(id => { try { localStorage.removeItem('parseh_editor_dir:' + id); } catch (e) {} }, fa);
  // F1: a Persian document's markup lines read left to right from the left, its Persian lines from the right
  for (const f of ['phone', 'tablet-sideways']) {
    await turned(f);
    await openEditor(fa);
    const t = await runAt('title:'), x = await runAt(':::exercise single-choice'), h = await runAt('# سلام');
    verdict(`${f}: F1 — each line its own way: "title:" and ":::exercise" start at the left, the Persian heading at the right`,
      t.bidi === 'plaintext' && t.left <= 20 && x.left <= 20 && h.right <= 20 && h.left > 40, JSON.stringify({t, x, h}));
  }
  await turned('phone');
  await openEditor(fa);
  // the override stays: ⋯ → Direction of the lines → every line right to left; back to each line its own way
  await viaMore('ae-m-dir');
  await waitFor(() => document.querySelector('.ae-dirsheet.dk-in'));
  await measure('F1: the direction sheet');
  const pressed = await p.evaluate(() => document.querySelector('.ae-dirsheet.dk-in [data-dir=own]').getAttribute('aria-pressed'));
  await tap('.ae-dirsheet.dk-in [data-dir=rtl]');
  await waitFor(() => ParsehStudioEditorDir.chosen() === 'rtl' && !document.querySelector('.ae-dirsheet'), null, 5000, 'every line right to left chosen, the sheet gone');
  await rest('the text turned');
  const all = await runAt('title:');
  await openEditor(fa);
  const kept = await runAt('title:');
  verdict('F1: ⋯ Direction of the lines → Every line right to left turns the whole text (the override), kept for the document',
    pressed === 'true' && all.bidi !== 'plaintext' && all.dir === 'rtl' && all.left > 40 && kept.bidi !== 'plaintext', JSON.stringify({pressed, all, kept}));
  await viaMore('ae-m-dir'); await waitFor(() => document.querySelector('.ae-dirsheet.dk-in'));
  await tap('.ae-dirsheet.dk-in [data-dir=own]');
  await waitFor(() => !ParsehStudioEditorDir.chosen() && !document.querySelector('.ae-dirsheet'), null, 5000, 'each line its own way chosen, the sheet gone');
  await rest('the text turned back');
  await openEditor(fa);
  const own = await runAt('title:');
  verdict('F1: … and Each line its own way brings the lines back, kept', own.bidi === 'plaintext' && own.left <= 20, JSON.stringify(own));

  // F3: the insert row's words under its glyphs, 48 px, the row on the screen, in a Persian and an English document
  for (const [id, f, last, word] of [[fa, 'phone', 'zwnj', 'ZWNJ'], [DOC, 'phone', 'zwnj', 'ZWNJ'], [DOC, 'phone-sideways', 'zwnj', 'ZWNJ']]) {
    await turned(f);
    await openEditor(id);
    await caretAt(0); await kbUp();
    const row = await p.evaluate(() => {
      const bar = [...document.querySelectorAll('.dk-keybar')].find(x => !x.hidden);
      return [...bar.querySelectorAll('.dk-keybar-row:not([hidden]) .dk-btn, [data-dk=more]')].map(b => {
        const r = b.getBoundingClientRect(), w = b.querySelector('.dk-key-word'), g = b.querySelector('.dk-key-glyph');
        const wr = w && w.getBoundingClientRect(), gr = g && g.getBoundingClientRect();
        return {key: b.getAttribute('data-dk-key') || b.getAttribute('data-dk'), word: w ? w.textContent : '', name: b.getAttribute('aria-label'),
                under: !!(wr && gr && wr.top >= gr.bottom - 1), w: r.width, h: r.height, in: r.left >= 0 && r.right <= innerWidth + 0.5,
                fits: !!(wr && wr.left >= r.left && wr.right <= r.right + 0.5)};
      });
    });
    const words = row.map(r => r.word).join(' · ');
    verdict(`${f}${id === fa ? ' (Persian)' : ' (English)'}: F3 — the row says ${words}, each word under its glyph and in its 48 px button, all on the screen`,
      words === 'Undo · Translit · Colour · Note · ' + word + ' · More' &&
      row.every(r => r.under && r.fits && r.in && r.w >= 47.5 && r.h >= 47.5 && r.name.indexOf(r.word) === 0), JSON.stringify(row));
    await p.evaluate(() => document.activeElement && document.activeElement.blur());
    await kbDown();
  }
  // the English document: « » is its own word (the sample's prose is English but its target Persian: ZWNJ there)
  const en = await newDoc('---\ntitle: Quotes\nlang: en\ntarget: it\n---\n\n# Quotes\n\nOne line.\n\nTwo.\n\nThree.\n\nFour.\n\nFive.\n');
  await turned('phone');
  await openEditor(en);
  await caretAt(-1); await kbUp();
  const g = await p.evaluate(() => { const b = document.querySelector('.dk-keybar:not([hidden]) [data-dk-key=guill]'); return b ? b.querySelector('.dk-key-word').textContent : ''; });
  verdict('F3: outside a Persian document the « » button says Quotes', g === 'Quotes', g);
  await p.evaluate(() => document.activeElement && document.activeElement.blur());
  await kbDown();

  // F2: the editor takes the theme: the page, the field and the insert row dark (sepia), the words at 4.5:1 or more
  for (const theme of ['dark', 'sepia', 'light']) {
    await p.evaluate(t => { try { localStorage.setItem('parseh_theme', t); } catch (e) {} }, theme);
    await openEditor(DOC);
    await caretAt(-1); await kbUp();
    const c = await p.evaluate(contrastIn);
    const dark = theme === 'dark';
    verdict(`F2 — ${theme}: the page, the field and the insert row take the theme; text ${c.text}, title ${c.title}, row ${c.glyph}/${c.word} : 1`,
      c.theme === theme && (dark ? c.page < 0.05 && c.field < 0.05 && c.keyBg < 0.05 : c.field > 0.6 && c.keyBg > 0.6) &&
      [c.text, c.title, c.word, c.glyph].every(v => v >= 4.5), JSON.stringify(c));
    if (theme === 'dark') await shot('review-F2-dark', 'F2: the editor in the dark');
    await p.evaluate(() => document.activeElement && document.activeElement.blur());
    await kbDown();
    if (theme !== 'light') {
      await tap('#ae-more'); await waitFor(() => document.querySelector('.ae-moresheet.dk-in'));
      const sh = await p.evaluate(() => { const rgb = t => t.match(/[\d.]+/g).map(Number);
        const b = rgb(getComputedStyle(document.querySelector('.ae-moresheet.dk-in')).backgroundColor);
        return (0.2126 * b[0] + 0.7152 * b[1] + 0.0722 * b[2]) / 255; });
      verdict(`F2 — ${theme}: the ⋯ sheet too (${sh.toFixed(2)})`, theme === 'dark' ? sh < 0.2 : sh > 0.8 && sh < 0.99, String(sh));
      await dev.back();
      await waitFor(() => !document.querySelector('.ae-moresheet'), null, 5000, 'the ⋯ sheet gone');
    }
  }
  await p.evaluate(() => { try { localStorage.removeItem('parseh_theme'); } catch (e) {} });

  // F5: "Preview", no clock while it is the text; the time of the text it shows only when it is stale
  await turned('tablet-sideways');
  await openEditor(DOC);
  const head = await p.evaluate(() => ({name: document.querySelector('.preview-head .ae-pv-name').textContent,
    status: document.querySelector('#pv-status').textContent, shown: !!document.querySelector('.preview-head').getClientRects().length}));
  verdict('F5: the preview\'s head says "Preview" and no time while the preview is the text', head.shown && head.name === 'Preview' && head.status === '', JSON.stringify(head));
  const failing = route => route.fulfill({status: 500, contentType: 'application/json', body: '{"ok":false,"error":"no answer"}'});
  await p.route('**/api/preview', failing);
  await caretAt(-1); await p.keyboard.insertText(' STALE');
  const stale = await waitFor(() => /shows the text of \d\d:\d\d/.test(document.querySelector('#pv-status').textContent)
    && document.querySelector('#pv-status').textContent, null, 6000, 'the stale time').catch(   // its timeout: what the status says, for the check
() => p.evaluate(() => document.querySelector('#pv-status').textContent));
  verdict('F5: a preview that could not follow the text says the time of the text it shows', /shows the text of \d\d:\d\d/.test(stale), stale);
  await shot('review-F5-stale', 'F5: the preview stale, its time');
  await p.unroute('**/api/preview', failing);
  await p.keyboard.insertText('!');
  const fresh = await seen(() => document.querySelector('#pv-status').textContent === '' && /STALE!/.test(document.querySelector('#sheet').textContent), null, 8000, 'fresh again');
  verdict('F5: … and drawn again, the time goes', !!fresh);
  await p.evaluate(() => { const s = document.querySelector('#src'); s.value = __appEdit.saved(); s.dispatchEvent(new Event('input')); });
  await turned('phone');
  await dropDrafts();
}

/* ======================= 6. the suite's own check: broken code must fail ======================= */
async function broken() {
  console.log('\nbroken code is caught');
  const cases = [
    ['More scrolled off the row (the kit pinned nothing)', u => /devkit\.css/.test(u), t => t.replace(/\.dk-keybar \[data-dk=more\]\{position:sticky;right:0;margin-left:0\}/, '.dk-keybar [data-dk=more]{position:static;margin-left:24px}').replace('.dk-keybar{overflow-x:hidden}', '.dk-keybar{overflow-x:auto}').replace(/\.dk-keybar-row\{display:flex;gap:var\(--dk-gap\);align-items:center;flex:1 1 auto;/, '.dk-keybar-row{display:flex;gap:40px;align-items:center;flex:none;'),
     async () => { await caretAt(-1); await kbUp();
       return p.evaluate(() => { const m = document.querySelector('.dk-keybar:not([hidden]) [data-dk=more]'); const r = m.getBoundingClientRect(); return r.right <= innerWidth + 0.5 && r.left >= 0; }); }],
    ['the caret not kept above the row (a textarea\'s own lines not scrolled)', u => /devkit\.js/.test(u), t => t.replace("if (f.tagName === 'TEXTAREA' && f.scrollHeight > f.clientHeight + 1 && !scrollerOf(f)) {", 'if (false) {'),
     async () => { await caretAt(-1); await kbUp();
       await p.evaluate(() => { document.querySelector('#src').scrollTop = 0; }); await p.keyboard.insertText('x'); await rest('the text after typing'); return caretOk(await caret()); }],
    // read from the server WITHOUT leaving the page: a reload's pagehide sends the text by another way (appedit's
    // flush), which a busy machine let through now and then -- the check then passed with the draft never kept as
    // typed (a0.7.1 fix B: found by tests/repeat.py --stress 2, 1 red of 5)
    ['the draft not kept as typed', u => /appedit\.js/.test(u), t => t.split('else draft.save();').join('else {}'),
     async () => { await caretAt(-1); await p.keyboard.insertText('\nlost?');
       // kept as typed: on the server within 1.5 s, as before (600 ms after the last key when the page keeps it)
       return !!(await seenHere(async () => { const d = ((await get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + DOC))).json || {}).draft;
                                              return !!d && /lost\?/.test(d.value.text); }, 'the draft on the server as typed', 1500)); }],
    // the review's F1: the field one direction for all its lines again (the scrambled `title:` of the review)
    ['each line not its own way (F1)', u => /appedit\.css/.test(u), t => t.replace('body.ae #src[data-lines=own]{unicode-bidi:plaintext;text-align:start}', ''),
     async () => { const fa = await newDoc('---\ntitle: سلام، شکسته\nlang: fa\n---\n\n# سلام\n\nیک.\n\nدو.\n\nسه.\n\nچهار.\n'); await openEditor(fa);
       return (await runAt('title:')).left <= 20; }],
  ];
  for (const [name, match, mangle, probe] of cases) {
    await dropDrafts();
    await turned('phone');
    const handler = async route => {
      const r = await route.fetch(); const t = await r.text();
      await route.fulfill({response: r, body: mangle(t)});
    };
    await p.context().route(u => match(u.pathname), handler);
    let ok = true;
    try { await openEditor(DOC); ok = await probe(); } catch (e) { ok = false; }
    await p.context().unroute(u => match(u.pathname), handler).catch(() => {});
    await p.context().unrouteAll({behavior: 'ignoreErrors'}).catch(() => {});
    await p.evaluate(() => document.activeElement && document.activeElement.blur()).catch(() => {});
    await kbDown();
    verdict('broken: ' + name + ' — caught', !ok);
  }
  await dropDrafts();
}

try {
  if (want('forms')) await forms();
  if (want('trip')) await trip();
  if (want('draft')) await draft();
  if (want('back')) await backOrder();
  if (want('note')) await note();
  if (want('fixb')) await fixB();
  if (want('review')) await reviewH();
  if (want('broken')) await broken();
  verdict('no page error', !flags.stack, flags.stack || '');
} catch (e) {
  verdict('the suite ran to its end', false, String(e.stack || e).slice(0, 900));
} finally {
  if (SHOTS && SHOTLIST.length) {
    const rows = SHOTLIST.map(s => `<figure><img src="${s.name}.png" loading="lazy"><figcaption>${s.name.replace(/--/, ' · ')}<br>${s.caption}</figcaption></figure>`).join('\n');
    await Deno.writeTextFile(SHOTS + '/index.html', `<!doctype html><meta charset="utf-8"><title>3D built — the editor on a device</title>
<style>body{font:14px system-ui;margin:16px;background:#f3eff1}figure{display:inline-block;vertical-align:top;margin:8px;width:300px}
img{max-width:300px;max-height:420px;border:1px solid #ccc;background:#fff}figcaption{font-size:12px}</style>
<h1>The studio editor on a device (a0.7.1, 3D, as built)</h1><p>tests/app_editor.mjs, by touch, in the five forms.</p>${rows}`);
  }
  await dev.close();
}
done();
