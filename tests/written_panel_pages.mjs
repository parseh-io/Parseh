// SPDX-License-Identifier: GPL-3.0-or-later
// THE WRITTEN ENTRIES IN THE READERS' PANELS (a0.8.7, the coordinator's order of 12-26 to lane written-panel;
// lib/written.js, loaded from Parseh at view time).  Driven on the real server (tests/glossjob_harness.py serve, every
// store in a temporary tree) over the SHIPPED written files and core's read-only dictionaries, at 1280 on the computer
// and at 390 in the app's frame, light and dark:
//   a) a book's word panel, Persian, Arabic and Japanese (the fixture books, every gloss blanked so a word's panel is
//      the dictionary's), built by this tree, and the Persian one built by a0.8.6's own tex2html (no rebuild): the
//      written block once, after the dictionary's answer and its credit and after the other lookup's block; the
//      panel grows and then scrolls, the block's credit reachable; every text readable (4.5:1);
//   b) the video's word panel (the Persian fixture video), the same checks;
//   c) the video's Vocabulary list on the computer and at 390: the AI lines, none that repeats its row's meaning;
//   d) the Dictionary door's written section at 390 in the app's frame (one drive, a shot).
// The chunk and the phrase are found by asking the server (a written entry in the answer), never written here.
//     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/written_panel_pages.mjs
import { chromium } from 'npm:playwright-core@1.52.0';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(ROOT);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const DATA = Deno.env.get('LOOKUP_DATA') || Deno.env.get('HOME') + '/.cache/parseh-a087-core';
const SHOTS = Deno.env.get('SHOTS') || Deno.env.get('HOME') + '/.cache/parseh-a087-lookup-both/shots-written';
const OLD_TAG = Deno.env.get('OLD_TAG') || 'a0.8.6';
const KEY = 'glossjob-test-key-0123456789abcdefghij';
const td = new TextDecoder(), sleep = ms => new Promise(r => setTimeout(r, ms));
await Deno.mkdir(SHOTS, {recursive: true});
let passed = 0, failed = 0;
const ok = (c, m, d) => { if (c) passed++; else failed++; console.log(`${c ? 'ok  ' : 'FAIL'} ${m}${c || !d ? '' : '  ' + d}`); };
const run = async (cmd, args) => {
  const o = await new Deno.Command(cmd, {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!o.success) throw Error(`${cmd} ${args.join(' ').slice(0, 80)}: ${td.decode(o.stderr)}`);
  return td.decode(o.stdout);
};
const TMP = await Deno.makeTempDir({prefix: 'parseh-written-panel-'});
const OLD = TMP + '/old';
await Deno.mkdir(OLD);
await run('bash', ['-c', `git archive ${OLD_TAG} lib markdown | tar -x -C "${OLD}"`]);
// a tree for one fixture book: every gloss blanked, the reader built by a0.8.6 (old) or this tree (new)
async function tree(name, book, which) {
  const t = `${TMP}/${name}`;
  const made = JSON.parse((await run(PY, ['tests/glossjob_harness.py', 'build', t, '--book', book])).trim().split('\n').pop());
  await run(PY, ['-c', String.raw`
import os, subprocess, sys
sys.path[:0] = ['tests', 'lib', 'markdown/exlex']
import texwrite as X
from pathlib import Path
b = Path(sys.argv[1]); repo = sys.argv[2]
for p in sorted(b.glob('ch*.tex')):
    for k, r in enumerate(X.read_chunks(str(p))):
        if r['macro'] != 'chp':
            X.edit_chunk(str(p), k, {f: '' for f in ('kana', 'tr', 'voc', 'en') if f in r['fields']})
r = subprocess.run([sys.executable, 'lib/tex2html.py', '--book', str(b)], capture_output=True, text=True, cwd=repo)
if r.returncode:
    raise SystemExit(r.stderr or r.stdout)
climb = os.path.relpath(repo, str(b / 'reader')).replace(os.sep, '/') + '/'
for page in (b / 'reader').glob('*.html'):
    page.write_text(page.read_text(encoding='utf-8').replace(climb, '/'), encoding='utf-8')
`, made.book_dir, which === 'old' ? OLD : ROOT]);
  return {t, made};
}
async function serve(t, app) {
  const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const port = l.addr.port; l.close();
  const hub = new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'serve', t, String(port), '--data', DATA, '--dict-only',
                                           ...(app ? ['--app'] : [])], stdout: 'null', stderr: 'null'}).spawn();
  const B = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 300; i++) { try { await (await fetch(B + '/')).text(); break; } catch (_e) { await sleep(300); } }
  return {B, stop: async () => { try { hub.kill('SIGTERM'); } catch (_e) { /* */ } await hub.status; }};
}
const prefs = (B, settings, cookie) => fetch(B + '/__prefs', {method: 'POST', headers: {'Content-Type': 'application/json', ...(cookie ? {cookie} : {})},
  body: JSON.stringify({settings, by: 'test'})}).then(r => r.text());
const lum = c => { const v = c.match(/[\d.]+/g).slice(0, 3).map(Number).map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; });
  return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
async function readable(p, sel, what) {
  const i = await p.evaluate(s => {
    const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length); if (!e) return null;
    let g = e, bg = 'rgba(0, 0, 0, 0)';
    while (g && /rgba\(0, 0, 0, 0\)|transparent/.test(bg)) { bg = getComputedStyle(g).backgroundColor; g = g.parentElement; }
    // the block's own opacity (its head and credit are dimmed): the ink as seen, mixed over its ground
    let op = 1; for (let a = e; a; a = a.parentElement) op *= +getComputedStyle(a).opacity;
    return {ink: getComputedStyle(e).color, bg: /rgba\(0, 0, 0, 0\)/.test(bg) ? 'rgb(255, 255, 255)' : bg, op};
  }, sel);
  if (!i) { ok(false, `${what}: ${sel} is there to be read`); return; }
  const a = i.ink.match(/[\d.]+/g).map(Number), b = i.bg.match(/[\d.]+/g).map(Number);
  const mix = `rgb(${[0, 1, 2].map(k => Math.round(a[k] * i.op + b[k] * (1 - i.op))).join(', ')})`;
  const x = lum(mix), y = lum(i.bg), r = (Math.max(x, y) + .05) / (Math.min(x, y) + .05);
  ok(r >= 4.5, `${what}: readable, ${r.toFixed(1)}:1`);
}
// a head of the shipped Persian file, read through its source's own function (never written here)
const WRITTEN_HEAD = (await run(PY, ['-c', "import sys; sys.path[:0] = ['lib']; import writtensource as w; print(w.rows('fa', 'en')[0]['head'])"])).trim();
const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [], away = [];
async function page(B, w, t, app) {
  const phone = w < 600;
  const ctx = await br.newContext({viewport: {width: w, height: phone ? 844 : 900}, colorScheme: t, serviceWorkers: 'block',
                                   ...(phone ? {isMobile: true, hasTouch: true} : {})});
  await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => (/^https:\/\/www\.youtube\.com\//.test(r.request().url()) || away.push(r.request().url()), r.abort()));
  if (app) await ctx.addCookies([{name: 'parseh_app_key', value: KEY, url: B}]);
  await ctx.addInitScript(th => { try { localStorage.setItem('parseh_theme', th); } catch (_e) { /* */ } }, t);
  const p = await ctx.newPage();
  p.on('pageerror', e => errs.push(`${w} ${t}: ${e.message}`));
  return p;
}
const PANEL = '#cloud:not([hidden]) .ddict, .m-dsheet .ddict, #cloud:not([hidden]) [data-written], .m-dsheet [data-written]';
async function openPanel(p) {
  if (await p.waitForSelector(PANEL, {timeout: 8000}).then(() => true, () => false)) return true;
  const btn = p.locator('#cloud:not([hidden]) .mkdict:visible, .m-dsheet .mkdict:visible').first();
  if (await btn.count()) await btn.click();
  return p.waitForSelector(PANEL, {timeout: 60000}).then(() => true, () => false);
}
// the panel's checks: the block once, its place, grow then scroll, readable
async function check(p, where, w, t, file) {
  const got = await openPanel(p);
  ok(got, `${where}: the word panel drawn`);
  if (!got) return;
  await p.waitForSelector('[data-written]', {timeout: 20000}).catch(() => {});
  await sleep(500);
  const f = await p.evaluate(() => {
    const vis = e => e && e.getClientRects().length;
    const blocks = [...document.querySelectorAll('#cloud [data-written], .m-dsheet [data-written]')].filter(vis);
    const b = blocks[0];
    if (!b) return {n: 0};
    const box = b.closest('.ddict') || b.parentElement;
    const after = s => [...box.querySelectorAll(s)].filter(vis).every(x => x.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    // the scroller the panel grows in: the nearest ancestor that scrolls
    let sc = b.parentElement;
    while (sc && sc !== document.body && !/(auto|scroll)/.test(getComputedStyle(sc).overflowY)) sc = sc.parentElement;
    const r = (sc && sc !== document.body ? sc : b).getBoundingClientRect();
    return {n: blocks.length, afterDict: after('.dw, .dsrc'), afterOther: after('.lkb'), ids: b.querySelectorAll('[data-written-id]').length,
            credit: !!b.querySelector('[data-written-credit]'), inside: r.top >= -1 && r.bottom <= innerHeight + 1,
            scrolls: !!(sc && sc !== document.body), over: sc ? sc.scrollHeight > sc.clientHeight + 2 : false};
  });
  ok(f.n === 1, `${where}: the written block once (${f.n})`);
  if (!f.n) return;
  ok(f.afterDict && f.afterOther, `${where}: after the dictionary's answer, its credit and the other lookup's block`);
  ok(f.ids > 0 && f.credit, `${where}: its entries (${f.ids}) and its credit`);
  const note = await p.locator('[data-written-credit]').first().innerText().catch(() => '');
  ok(note.trim() === 'Written by an AI model, checked by a second · Licences', `${where}: the note is one line: ${note.trim()}`);
  ok(f.inside && f.scrolls, `${where}: the panel stays in the window and scrolls (${f.over ? 'more than it holds' : 'all of it in view'})`);
  await p.locator('[data-written-credit]').first().scrollIntoViewIfNeeded().catch(() => {});
  ok(await p.locator('[data-written-credit]').first().isVisible().catch(() => false), `${where}: the credit reached by scrolling`);
  await readable(p, '[data-written] .pw-m', `${where}: a written meaning`);
  await readable(p, '[data-written] .pw-head', `${where}: the block's label`);
  await readable(p, '[data-written] .pw-credit', `${where}: its credit`);
  await p.locator('[data-written]').first().scrollIntoViewIfNeeded().catch(() => {});
  await p.screenshot({path: file});
}
try {
  // ================ a) THE BOOKS
  for (const [name, book, which] of [['fa', 'tests/fixtures/books/persian/mini-fa', 'new'], ['fa-old', 'tests/fixtures/books/persian/mini-fa', 'old'],
                                     ['ar', 'tests/fixtures/books/arabic/mini-ar', 'new'], ['ja', 'tests/fixtures/books/japanese/mini-ja', 'new']]) {
    const {t: T, made} = await tree(name, book, which);
    const page0 = await Deno.readTextFile(made.book_dir + '/reader/index.html');
    if (which === 'old') ok(!page0.includes('ParsehWritten'), `the reader built by ${OLD_TAG} has no call of its own`);
    const S = await serve(T, false), A = await serve(T, true);
    try {
      const p0 = await page(S.B, 1280, 'light', false);
      await p0.goto(`${S.B}${made.book}/reader/`);
      await p0.waitForFunction(() => typeof DICT === 'object' && DICT.ready, null, {timeout: 60000});
      const n = await p0.evaluate(async () => {
        for (const el of document.querySelectorAll('.p1 [data-c]')) {
          const n = +el.dataset.c, s = SRC[n] || [];
          if (!s[1]) continue;
          const j = await (await fetch('__lookup', {method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({text: s[1], sentence: chunkCtx(n).sentence || ''})})).json();
          if ((j.written_rows || []).some(r => (r.written || []).length)) return n;
        }
        return -1;
      });
      await p0.context().close();
      ok(n >= 0, `${name}: a chunk with written entries, found by asking the server (${n})`);
      if (n < 0) continue;
      for (const [w, app] of [[1280, false], [390, true]]) for (const t of ['light', 'dark']) {
        const B = app ? A.B : S.B, where = `${name} book ${app ? 'app 390' : 'computer 1280'} ${t}`;
        await prefs(B, {parseh_theme: {v: t, at: Date.now() / 1000}}, app ? 'parseh_app_key=' + KEY : '');
        const p = await page(B, w, t, app);
        await p.goto(`${B}${made.book}/reader/`);
        await p.waitForFunction(() => typeof DICT === 'object' && DICT.ready, null, {timeout: 60000});
        await p.evaluate(() => { try { setHover(true); } catch (_e) { /* */ } dictSwitch(DICT, dictBtn, 'dict', true); });
        const x = p.locator(`.p1 [data-c="${n}"]`).first();
        await x.scrollIntoViewIfNeeded();
        if (app) await x.tap(); else await x.hover();
        await check(p, where, w, t, `${SHOTS}/book-${name}-${app ? 'app-390' : 'computer-1280'}-${t}.png`);
        await p.context().close();
      }
      if (name !== 'fa') continue;
      // ================ b) THE VIDEO (the Persian fixture, in the same tree) and c) its Vocabulary list
      const open = async (B, w, t, app) => {
        const p = await page(B, w, t, app);
        await p.addInitScript(() => { try { localStorage.setItem('yt_dict', '1'); } catch (_e) { /* */ } });
        await p.goto(B + '/youtube/v/' + made.video + '/');
        await p.waitForSelector('#segs .seg .w', {timeout: 60000});
        return p;
      };
      const q0 = await open(S.B, 1280, 'light', false);
      const at = await q0.evaluate(async id => {
        for (const w of document.querySelectorAll('#segs .seg .w[data-j]')) {
          const text = (w.querySelector('.fa') || w).textContent.trim();
          if (!text) continue;
          const j = await (await fetch('/youtube/api/lookup', {method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({video: id, text, register: 'spoken'})})).json();
          if ((j.written_rows || []).some(r => (r.written || []).length)) return [w.closest('.seg').dataset.i, w.dataset.j];
        }
        return null;
      }, made.video);
      await q0.context().close();
      ok(!!at, `the video: a phrase with written entries, found by asking the server (${at})`);
      // that phrase's vocabulary line left out in the tree's copy: hovered, its cloud is the dictionary's, as an
      // unglossed chunk's is (the player reads its annotations as it is served)
      if (at) {
        const f = `${made.video_dir}/annotations.json`, ann = JSON.parse(await Deno.readTextFile(f));
        Object.assign(ann.segments[+at[0]].chunks[+at[1]], {voc: '', tr: '', en: ''});
        await Deno.writeTextFile(f, JSON.stringify(ann));
      }
      for (const [w, app] of [[1280, false], [390, true]]) for (const t of ['light', 'dark']) {
        const B = app ? A.B : S.B, where = `video ${app ? 'app 390' : 'computer 1280'} ${t}`;
        await prefs(B, {parseh_theme: {v: t, at: Date.now() / 1000}}, app ? 'parseh_app_key=' + KEY : '');
        if (at) {
          const p = await open(B, w, t, app);
          const x = p.locator(`#segs .seg[data-i="${at[0]}"] .w[data-j="${at[1]}"]`).first();
          await x.scrollIntoViewIfNeeded();
          if (app) await x.tap(); else await x.hover();
          await check(p, where, w, t, `${SHOTS}/video-${app ? 'app-390' : 'computer-1280'}-${t}.png`);
          await p.context().close();
        }
        // the Vocabulary list: its button where the page shows one, else the page's own handle (the app's sheet)
        const p = await open(B, w, t, app);
        const asked = [];
        p.on('request', r => { const b = r.postData() || ''; if (/\/youtube\/api\/lookup$/.test(r.url()) && b.includes('"written"')) asked.push(b); });
        await p.waitForFunction(() => window.ParsehPlayer && ParsehPlayer.vocab && ParsehPlayer.vocab.panel(), null, {timeout: 30000}).catch(() => {});
        const btn = p.locator('.vocab-btn:visible').first();
        if (await btn.count()) await btn.click(); else await p.evaluate(() => ParsehPlayer.vocab.panel().open());
        await p.waitForSelector('.vocab-wrap .vr', {timeout: 30000}).catch(() => {});
        await p.waitForSelector('[data-vr-written]', {timeout: 30000}).catch(() => {});
        const rows = await p.evaluate(() => [...document.querySelectorAll('.vocab-wrap .vr')].map(li => ({
          mean: ((li.querySelector('.vr-mean') || {}).textContent || '').trim(),
          ai: ((li.querySelector('[data-vr-written] span[lang]') || {}).textContent || '').trim()})));
        const ai = rows.filter(r => r.ai);
        const parts = s => s.toLowerCase().split(/[;·,]/).map(x => x.trim()).filter(Boolean);
        await sleep(1500);
        ok(rows.length > 0 && asked.length === 1 && asked[0].includes('"written_said"'),
           `vocabulary ${where}: ${rows.length} rows; the written entries asked once, each row's meaning beside (${asked.length}); ${ai.length} AI lines`);
        ok(ai.every(r => !parts(r.ai).some(x => parts(r.mean).includes(x))), `vocabulary ${where}: no AI line repeats its row's meaning`,
           JSON.stringify(ai.filter(r => parts(r.ai).some(x => parts(r.mean).includes(x))).slice(0, 3)));
        if (ai.length) await readable(p, '[data-vr-written]', `vocabulary ${where}: an AI line`);
        await p.locator('[data-vr-written]').first().scrollIntoViewIfNeeded().catch(() => {});
        await p.screenshot({path: `${SHOTS}/vocabulary-video-${app ? 'app-390' : 'computer-1280'}-${t}.png`});
        await p.context().close();
      }
      // ================ d) THE DICTIONARY DOOR'S WRITTEN SECTION at 390 in the app's frame
      for (const t of ['light', 'dark']) {
        await prefs(A.B, {parseh_theme: {v: t, at: Date.now() / 1000}}, 'parseh_app_key=' + KEY);
        const p = await page(A.B, 390, t, true);
        await p.goto(A.B + '/dictionary/fa/?q=' + encodeURIComponent(WRITTEN_HEAD));
        const sec = await p.waitForSelector('text=Written entries (AI model)', {timeout: 30000}).then(() => true, () => false);
        ok(sec, `door app 390 ${t}: the written section`);
        const bx = await p.evaluate(() => { const r = document.documentElement.scrollWidth; return r; });
        ok(bx <= 391, `door app 390 ${t}: nothing wider than the window (${bx})`);
        await p.locator('text=Written entries (AI model)').first().scrollIntoViewIfNeeded().catch(() => {});
        await p.screenshot({path: `${SHOTS}/door-written-app-390-${t}.png`});
        await p.context().close();
      }
    } finally {
      await S.stop(); await A.stop();
    }
  }
  ok(!errs.length, 'no page error', errs.join(' | '));
  ok(!away.length, 'nothing asked off the computer', away.join(' | '));
} finally {
  await br.close();
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
console.log(`\nwritten_panel_pages: ${passed} checks passed${failed ? ', ' + failed + ' FAILED' : ''}`);
console.log('COUNTS ' + JSON.stringify({passed, failed, skipped: 0}));
Deno.exit(failed ? 1 : 0);
