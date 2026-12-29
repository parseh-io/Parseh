// SPDX-License-Identifier: GPL-3.0-or-later
// Needs: dict:fa
//   (what the set-up must hold: tests/run_browser.py reads it; the panel needs a Persian dictionary)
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
//   - a COMPOUND's row (هیچ جایِ -> هیچ‌جا) has its own "Open in the Dictionary": its address carries the headword and
//     the pieces (pieces=<at>:<len>,..., no at), and the framed door marks every piece in the sentence (the pages
//     lane's 45984a47, carried into this moved form; it needs the dictdoor lane's given_pieces, 19b2d6bd: on a tree
//     without it that part is skipped, said, and the rest runs);
//   - no request leaves the computer; no page error.
//   deno run --allow-all tests/dictlink_app_frame.mjs     (CHROME_BIN, PARSEH_PYTHON; DICTLINK_DATA: the dictionaries)
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, done, skip, skipped, sleep, until } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(ROOT);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
// the dictionaries: DICTLINK_DATA's, else the checkout's own where it has a Persian one (the runner's copies do)
const hasFa = d => { try { return [...Deno.readDirSync(d + '/dict')].some(f => /^fa\b.*\.db$/.test(f.name)); } catch (_e) { return false; } };
const DATA = Deno.env.get('DICTLINK_DATA') || (hasFa(ROOT) ? ROOT : '');
const KEY = 'glossjob-test-key-0123456789abcdefghij';
const td = new TextDecoder();

const bridge = await Deno.readTextFile('lib/appbridge.js');
if (!/\bapp: app\b/.test(bridge) || !(await Deno.stat('lib/dictlink.js').catch(() => null))) {
  skip('this tree lacks ParsehBridge.app() (lib/appbridge.js, the dictdoor lane 449af020) or lib/dictlink.js ' +
       '(the pages lane): the check needs both lanes placed together');
}
// a compound's pieces marked by the door (lib/dictdoor.py's given_pieces, the dictdoor lane 19b2d6bd)
const PIECES = /def given_pieces\(/.test(await Deno.readTextFile('lib/dictdoor.py').catch(() => ''));
if (!DATA) {
  skip('neither DICTLINK_DATA nor this checkout has a Persian dict/fa*.db (the panel needs one)');
}
let MADE = null;
// the harness's tree, then the book's glosses taken out and the online dictionaries switched on, before it serves
async function build(TMP) {
const out = await new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'build', TMP], stdout: 'piped', stderr: 'piped'}).output();
if (!out.success) throw Error(td.decode(out.stderr));
MADE = JSON.parse(td.decode(out.stdout).trim().split('\n').pop());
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
}
const hub = await startServer({harness: 'tests/glossjob_harness.py', build,
                               args: ['serve', '{tree}', '{port}', '--data', DATA, '--dict-only', '--app'], ready: '/'});
const B = hub.base;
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
    check(await p.evaluate(() => document.documentElement.getAttribute('data-theme')) === t, `${tag}: drawn ${t}`);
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
    check(await link.count() > 0, `${tag}: "Open in the Dictionary" under a word of the panel`);
    if (!(await link.count())) { await ctx.close(); continue; }
    const href = await link.getAttribute('href'), q = new URL(href, B).searchParams.get('q');
    await link.tap();
    await p.locator('.pz-dlsheet iframe').waitFor({timeout: 10000}).catch(() => {});
    const src = await p.locator('.pz-dlsheet iframe').getAttribute('src').catch(() => '');
    check(src === href + '&frame=sheet', `${tag}: the door in the sheet, frame=sheet in its address`, src);
    let fr = null;
    for (let i = 0; i < 100 && !fr; i++) { fr = p.frames().find(f => f.url().includes('/dictionary/fa/')); if (!fr) await sleep(100); }
    check(!!fr, `${tag}: the door's page is in the frame`);
    if (!fr) { await ctx.close(); continue; }
    await fr.waitForLoadState('domcontentloaded');
    // lib/parseh.js asks for the bridge's script itself, so it can come after the page is read
    await fr.waitForFunction(() => window.ParsehBridge, null, {timeout: 10000}).catch(() => {});
    const seen = await fr.evaluate(() => [Object.prototype.hasOwnProperty.call(window, 'ParsehApp') ? typeof window.ParsehApp : 'none',
      !!(window.ParsehBridge && window.ParsehBridge.app && window.ParsehBridge.app() && window.ParsehBridge.app().mark === "the reader's")]);
    check(seen[0] === 'none' && seen[1], `${tag}: the frame has no app object of its own; ParsehBridge.app() gives the reader's`, JSON.stringify(seen));
    const row = fr.locator('[data-dd-online="dehkhoda"]');
    await row.waitFor({timeout: 20000}).catch(() => {});
    check(await row.count() > 0, `${tag}: Dehkhoda's row is in the framed door (the online dictionaries on)`);
    if (await row.count()) {
      const need = await row.locator('[data-dd-need]').count();
      check(need === 0, `${tag}: it offers the app's way, no "needs the extension" or "a newer app"`,
         need ? await row.locator('[data-dd-need]').textContent() : '');
      const ask = row.locator('[data-dd-ask]').first();
      await ask.waitFor({timeout: 5000}).catch(() => {});
      if (await ask.count()) await ask.tap();
      await p.waitForFunction(() => (window.__asked || []).length > 0, null, {timeout: 5000}).catch(() => {});
      const asked = await p.evaluate(() => window.__asked);
      check(asked.length === 1 && asked[0][0] === 'dehkhoda' && asked[0][1] === q, `${tag}: its press asks the reader's app object for ${q}`, JSON.stringify(asked));
      check(/was closed before its entry was read/.test(await row.textContent()), `${tag}: the fixture's "closed" said in the row`);
    }
    await p.locator('.pz-dlsheet [data-pz-dlback]').tap();
    check(!(await p.locator('.pz-dlsheet').count()), `${tag}: ← closes the sheet`);
    // A COMPOUND'S ROW (هیچ جایِ → هیچ‌جا): its own control, its headword and pieces; the framed door marks every piece
    if (!PIECES) {
      skipped(`${tag}: the compound's row and its pieces`, "this tree lacks lib/dictdoor.py's given_pieces (the dictdoor lane, 19b2d6bd)");
    } else {
      const clink = p.locator('#cloud .dcpd .pz-dictlink:visible, .m-dsheet .dcpd .pz-dictlink:visible').first();
      if (!(await clink.count())) await x.tap();
      const shown = await until(() => clink.count(), "the compound's row with its link", {ms: 15000}).catch(() => 0);
      check(shown > 0, `${tag}: the compound's row has its own "Open in the Dictionary"`);
      if (shown) {
        const ch = await clink.getAttribute('href'), sp = new URL(ch, B).searchParams;
        const S = Array.from(sp.get('s') || '');
        const want = (sp.get('pieces') || '').split(',').filter(Boolean).map(z => z.split(':').map(Number))
          .map(([a, n]) => S.slice(a, a + n).join(''));
        check(want.length >= 1 && !sp.has('at'), `${tag}: the compound's address: q ${sp.get('q')}, pieces ${sp.get('pieces')}, no at`);
        await clink.tap();
        const csrc = await until(() => p.locator('.pz-dlsheet iframe').getAttribute('src').catch(() => ''),
                                 "the compound's door in the sheet", {ms: 10000}).catch(() => '');
        check(csrc === ch + '&frame=sheet', `${tag}: the compound's door in the sheet, frame=sheet`, csrc);
        const cf = await until(() => p.frames().find(f => f.url().includes('pieces=')), "the compound's door loaded", {ms: 10000}).catch(() => null);
        const marks = cf ? await until(() => cf.evaluate(() => { const m = [...document.querySelectorAll('[data-dd-sentence] mark')];
                                                                return m.length ? m.map(e => e.textContent) : null; }),
                                       'the door marking the pieces', {ms: 20000}).catch(() => []) : [];
        check(JSON.stringify(marks) === JSON.stringify(want), `${tag}: the door marks every piece of it in the sentence (${marks.join(' | ')})`,
              JSON.stringify(want));
        await p.locator('.pz-dlsheet [data-pz-dlback]').tap();
        await until(async () => !(await p.locator('.pz-dlsheet').count()), "the compound's sheet closed", {ms: 5000}).catch(() => false);
        check(!(await p.locator('.pz-dlsheet').count()), `${tag}: ← closes the compound's sheet`);
      }
    }
    await ctx.close();
  }
  check(!errs.length, 'no page error', errs.join(' | '));
  check(!away.length, 'no request left the computer', away.slice(0, 3).join(' '));
} finally {
  await br.close();
  await hub.stop();
}
done();
