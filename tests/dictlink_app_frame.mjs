// SPDX-License-Identifier: GPL-3.0-or-later
// THE DOOR IN THE APP'S SHEET REACHES THE APP (a0.8.7): a JOINT check of two lanes' work, the pages lane's
// "Open in the Dictionary" sheet (lib/dictlink.js) and the dictdoor lane's ParsehBridge.app() (lib/appbridge.js,
// 449af020).  NEEDS BOTH: on a tree without ParsehBridge.app() it says so and is skipped (exit 77).
//
// On the Persian fixture book of tests/glossjob_harness.py (its glosses taken out, so the reader's dictionary panel
// is drawn), over the real dictionaries (--data, read only), in the app mode, at the phone's form and the tablet's,
// light and dark:
//   - a stand-in for the app's object (ParsehApp.onlineDictionary) is put on the READER's window only, never by an
//     init script (which every frame would run), and the online dictionaries are switched on in the tree;
//   - a word's "Open in the Dictionary" opens the door in the sheet (frame=sheet in its address);
//   - in the frame the door has no ParsehApp of its own, and ParsehBridge.app() gives the reader's;
//   - Dehkhoda's row there offers the app's way (no "needs the Parseh link extension", no "needs a newer app"),
//     and its press asks the reader's stand-in for the word -- the fixture answers "closed" and the door says so;
//   - no request leaves the computer; no page error.
//   deno run --allow-all tests/dictlink_app_frame.mjs     (CHROME_BIN, PARSEH_PYTHON; DICTLINK_DATA: the dictionaries)
import { chromium } from 'npm:playwright-core@1.52.0';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(ROOT);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const DATA = Deno.env.get('DICTLINK_DATA') || '';
const KEY = 'glossjob-test-key-0123456789abcdefghij';
const td = new TextDecoder(), sleep = ms => new Promise(r => setTimeout(r, ms));
let passed = 0, failed = 0;
const ok = (c, m, d) => { if (c) passed++; else failed++; console.log(`${c ? 'ok  ' : 'FAIL'} ${m}${c || !d ? '' : '  ' + d}`); };
const counts = skipped => console.log('COUNTS ' + JSON.stringify({passed, failed, skipped}));

const bridge = await Deno.readTextFile('lib/appbridge.js');
const door = await Deno.readTextFile('lib/dictdoor.py').catch(() => '');
if (!/\bapp: app\b/.test(bridge) || !/def given_pieces\(/.test(door) || !(await Deno.stat('lib/dictlink.js').catch(() => null))) {
  console.log('SKIP: this tree lacks ParsehBridge.app() (lib/appbridge.js, the dictdoor lane 449af020), a compound\'s pieces ' +
              '(lib/dictdoor.py, 19b2d6bd) or lib/dictlink.js (the pages lane): the check needs both lanes placed together');
  counts(1);
  Deno.exit(77);
}
if (!DATA) {
  console.log('SKIP: DICTLINK_DATA names no folder with dict/*.db (a Persian dictionary is needed for the panel)');
  counts(1);
  Deno.exit(77);
}
const TMP = await Deno.makeTempDir({prefix: 'parseh-dlframe-'});
const out = await new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'build', TMP], stdout: 'piped', stderr: 'piped'}).output();
if (!out.success) throw Error(td.decode(out.stderr));
const MADE = JSON.parse(td.decode(out.stdout).trim().split('\n').pop());
// the book's glosses taken out (the panel is for a chunk nobody glossed); the online dictionaries switched on
const prep = await new Deno.Command(PY, {args: ['-c', `
import json, os, sys
sys.path[:0] = ['tests', 'lib', 'markdown/exlex']
import texwrite as X, mobile_harness
from pathlib import Path
b = Path(sys.argv[1]); p = str(b / 'ch1.tex')
for k, r in enumerate(X.read_chunks(p)):
    if r['macro'] != 'chp':
        X.edit_chunk(p, k, {f: '' for f in ('kana', 'tr', 'voc', 'en') if f in r['fields']})
mobile_harness.built_reader(b)
c = Path(sys.argv[2]) / 'config'; c.mkdir(parents=True, exist_ok=True)
(c / 'online-dictionaries.json').write_text(json.dumps({'on': True}))
`, MADE.book_dir, TMP], stdout: 'piped', stderr: 'piped'}).output();
if (!prep.success) throw Error(td.decode(prep.stderr));
const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const port = l.addr.port; l.close();
const hub = new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'serve', TMP, String(port), '--data', DATA, '--dict-only', '--app'],
                                  stdout: 'null', stderr: 'piped'}).spawn();
const B = `http://127.0.0.1:${port}`;
for (let i = 0; i < 300; i++) { try { await (await fetch(B + '/')).text(); break; } catch (_e) { await sleep(300); } }
const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [], away = [];
try {
  for (const [w, h, form] of [[390, 844, 'phone'], [800, 1280, 'tablet']]) for (const t of ['light', 'dark']) {
    const tag = `${form} ${t}`;
    const ctx = await br.newContext({viewport: {width: w, height: h}, isMobile: true, hasTouch: true, deviceScaleFactor: 2});
    await ctx.addCookies([{name: 'parseh_app_key', value: KEY, url: B}]);
    await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.abort());
    ctx.on('request', r => { const u = r.url(); if (!/^(https?:\/\/127\.0\.0\.1:\d+\/|data:|blob:|about:)/.test(u)) away.push(u); });
    await ctx.addInitScript(x => { try { localStorage.setItem('parseh_theme', x); } catch (_e) {} }, t);
    const p = await ctx.newPage();
    p.on('pageerror', e => errs.push(`${tag}: ${e.message}`));
    await p.goto(`${B}${MADE.book}/reader/`);
    await p.waitForFunction(x => document.documentElement.getAttribute('data-theme') === x, t, {timeout: 10000}).catch(() => {});
    ok(await p.evaluate(() => document.documentElement.getAttribute('data-theme')) === t, `${tag}: drawn ${t}`);
    await p.waitForFunction(() => typeof DICT === 'object' && DICT.ready && DICT.words, null, {timeout: 30000}).catch(() => {});
    // the app's object, on the reader's window only
    await p.evaluate(() => {
      window.__asked = [];
      window.ParsehApp = Object.assign(window.ParsehApp || {}, {mark: 'the reader\'s', onlineDictionary: {
        lookUp: (key, q) => { window.__asked.push([key, q]); return Promise.resolve({state: 'closed'}); }}});
      try { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); } catch (_e) {}
    });
    const n = await p.evaluate(() => { for (let n = 0; n < SRC.length; n++) if ((SRC[n] || [])[1] && document.querySelector(`.p1 [data-c="${n}"]`)) return n; return -1; });
    const x = p.locator(`.p1 [data-c="${n}"]`).first();
    await x.scrollIntoViewIfNeeded();
    await x.tap();
    const link = p.locator('#cloud .pz-dictlink:visible, .m-dsheet .pz-dictlink:visible').first();
    await link.waitFor({timeout: 30000}).catch(() => {});
    ok(await link.count() > 0, `${tag}: "Open in the Dictionary" under a word of the panel`);
    if (!(await link.count())) { await ctx.close(); continue; }
    const href = await link.getAttribute('href'), q = new URL(href, B).searchParams.get('q');
    await link.tap();
    await p.locator('.pz-dlsheet iframe').waitFor({timeout: 10000}).catch(() => {});
    const src = await p.locator('.pz-dlsheet iframe').getAttribute('src').catch(() => '');
    ok(src === href + '&frame=sheet', `${tag}: the door in the sheet, frame=sheet in its address`, src);
    let fr = null;
    for (let i = 0; i < 100 && !fr; i++) { fr = p.frames().find(f => f.url().includes('/dictionary/fa/')); if (!fr) await sleep(100); }
    ok(!!fr, `${tag}: the door's page is in the frame`);
    if (!fr) { await ctx.close(); continue; }
    await fr.waitForLoadState('domcontentloaded');
    const seen = await fr.evaluate(() => [Object.prototype.hasOwnProperty.call(window, 'ParsehApp') ? typeof window.ParsehApp : 'none',
      !!(window.ParsehBridge && window.ParsehBridge.app && window.ParsehBridge.app() && window.ParsehBridge.app().mark === "the reader's")]);
    ok(seen[0] === 'none' && seen[1], `${tag}: the frame has no app object of its own; ParsehBridge.app() gives the reader's`, JSON.stringify(seen));
    const row = fr.locator('[data-dd-online="dehkhoda"]');
    await row.waitFor({timeout: 20000}).catch(() => {});
    ok(await row.count() > 0, `${tag}: Dehkhoda's row is in the framed door (the online dictionaries on)`);
    if (await row.count()) {
      const need = await row.locator('[data-dd-need]').count();
      ok(need === 0, `${tag}: it offers the app's way, no "needs the extension" or "a newer app"`,
         need ? await row.locator('[data-dd-need]').textContent() : '');
      const ask = row.locator('[data-dd-ask]').first();
      await ask.waitFor({timeout: 5000}).catch(() => {});
      if (await ask.count()) await ask.tap();
      await sleep(800);
      const asked = await p.evaluate(() => window.__asked);
      ok(asked.length === 1 && asked[0][0] === 'dehkhoda' && asked[0][1] === q, `${tag}: its press asks the reader's app object for ${q}`, JSON.stringify(asked));
      ok(/was closed before its entry was read/.test(await row.textContent()), `${tag}: the fixture's "closed" said in the row`);
    }
    await p.locator('.pz-dlsheet [data-pz-dlback]').tap();
    ok(!(await p.locator('.pz-dlsheet').count()), `${tag}: ← closes the sheet`);
    // A COMPOUND'S ROW (هیچ جایِ → هیچ‌جا): its own control, its headword and pieces; the framed door marks every piece
    const clink = p.locator('#cloud .dcpd .pz-dictlink:visible, .m-dsheet .dcpd .pz-dictlink:visible').first();
    if (!(await clink.count())) { await x.tap(); await clink.waitFor({timeout: 15000}).catch(() => {}); }
    ok(await clink.count() > 0, `${tag}: the compound's row has its own "Open in the Dictionary"`);
    if (await clink.count()) {
      const ch = await clink.getAttribute('href'), sp = new URL(ch, B).searchParams;
      const S = Array.from(sp.get('s') || '');
      const want = (sp.get('pieces') || '').split(',').filter(Boolean).map(z => z.split(':').map(Number))
        .map(([a, n]) => S.slice(a, a + n).join(''));
      ok(want.length >= 1 && !sp.has('at'), `${tag}: the compound's address: q ${sp.get('q')}, pieces ${sp.get('pieces')}, no at`);
      await clink.tap();
      await p.locator('.pz-dlsheet iframe').waitFor({timeout: 10000}).catch(() => {});
      const csrc = await p.locator('.pz-dlsheet iframe').getAttribute('src').catch(() => '');
      ok(csrc === ch + '&frame=sheet', `${tag}: the compound's door in the sheet, frame=sheet`, csrc);
      let cf = null;
      for (let i = 0; i < 100 && !cf; i++) { cf = p.frames().find(f => f.url().includes('pieces=')); if (!cf) await sleep(100); }
      if (cf) await cf.waitForFunction(() => document.querySelector('[data-dd-sentence] mark'), null, {timeout: 20000}).catch(() => {});
      const marks = cf ? await cf.evaluate(() => [...document.querySelectorAll('[data-dd-sentence] mark')].map(m => m.textContent)) : [];
      ok(JSON.stringify(marks) === JSON.stringify(want), `${tag}: the door marks every piece of it in the sentence (${marks.join(' | ')})`,
         JSON.stringify(want));
      await p.locator('.pz-dlsheet [data-pz-dlback]').tap();
      ok(!(await p.locator('.pz-dlsheet').count()), `${tag}: ← closes the compound's sheet`);
    }
    await ctx.close();
  }
  ok(!errs.length, 'no page error', errs.join(' | '));
  ok(!away.length, 'no request left the computer', away.slice(0, 3).join(' '));
} finally {
  await br.close();
  try { hub.kill('SIGTERM'); } catch (_e) {}
  await hub.status;
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
console.log(`${passed} checks passed, ${failed} failed`);
counts(0);
Deno.exit(failed ? 1 : 0);
