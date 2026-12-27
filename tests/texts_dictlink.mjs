// SPDX-License-Identifier: GPL-3.0-or-later
// "OPEN IN THE DICTIONARY" ON THE TEXTS SHELF (a0.8.7, lib/texts.js through lib/dictlink.js): a text's chunk, opened,
// has the control the readers have, with the chunk, its sentence and its place there -- driven on the real page over
// tests/glossjob_harness.py (no dictionary needed: the control is the page's), a text kept through its own door and
// its sentences written into the tree's store:
//   * the computer's browser at 1280, light and dark: the chunk «dorme.» of «Il gatto dorme.» -> /dictionary/it/
//     ?q=dorme&s=Il gatto dorme.&at=9 (the full stop is not the word), a new tab (target _blank);
//   * the app at 390, light and dark: a tap opens the Dictionary in the sheet (its address + &frame=sheet), "← Back to
//     the text" closes it and the chunk's sheet is still open;
//   * no page error, nothing asked off this computer.
//     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/texts_dictlink.mjs
import { chromium } from 'npm:playwright-core@1.52.0';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(ROOT);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const KEY = 'glossjob-test-key-0123456789abcdefghij';
const td = new TextDecoder(), sleep = ms => new Promise(r => setTimeout(r, ms));
let passed = 0, failed = 0;
const ok = (c, m, d) => { if (c) passed++; else failed++; console.log(`${c ? 'ok  ' : 'FAIL'} ${m}${c || !d ? '' : '  ' + d}`); };
async function run(args) {
  const o = await new Deno.Command(PY, {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!o.success) throw Error(td.decode(o.stderr).slice(-800));
  return td.decode(o.stdout);
}

const TMP = await Deno.makeTempDir({prefix: 'parseh-txdl-'});
await run(['tests/glossjob_harness.py', 'build', TMP]);
// two servers over the one tree: the computer's, and the app's (--app answers the app alone)
async function up(app) {
  const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const port = l.addr.port; l.close();
  const hub = new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'serve', TMP, String(port)].concat(app ? ['--app'] : []),
                                    stdout: 'null', stderr: 'null'}).spawn();
  const B = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 300; i++) { try { await (await fetch(B + '/', app ? {headers: {Cookie: 'parseh_app_key=' + KEY}} : {})).text(); break; } catch (_e) { await sleep(300); } }
  return {hub, B};
}
const HUBS = {computer: await up(false), app: await up(true)};
const B = HUBS.computer.B;
const nt = await (await fetch(B + '/texts/api/new', {method: 'POST', headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({text: 'Il gatto dorme. Il cane abbaia.', code: 'it', gloss: 'en', title: 'Gatto'})})).json();
ok(nt.ok, 'a text kept on the shelf through its own door');
await run(['-c', String.raw`
import sys
sys.path[:0] = ['lib', 'tests']
import texts
from test_glossdoubt import doubt
texts.STORE = sys.argv[1]
texts.keep_sentence("it", "en", "Il gatto dorme.", {"chunks": [{"fa": "Il gatto", "en": "the cat"},
    {"fa": "dorme.", "en": "is asleep", "voc": r"\dw{dormire}{} to sleep", "doubt": doubt(silent=True)}], "by": "parseh"}, None)
texts.keep_sentence("it", "en", "Il cane abbaia.", {"chunks": [{"fa": "Il cane", "en": "the dog", "doubt": doubt()},
    {"fa": "abbaia.", "en": "barks", "doubt": doubt(silent=True), "reviewed": {"by": "x", "outcome": "kept", "dv": 1}}], "by": "parseh"}, None)
`, TMP + '/texts']);
const PATH0 = `/texts/${nt.text.folder}/${nt.text.id}/`;

const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [], away = [];
try {
  for (const [w, h, app] of [[1280, 900, false], [390, 844, true]]) for (const t of ['light', 'dark']) {
    const tag = `${app ? 'app 390' : 'computer 1280'} ${t}`;
    const ctx = await br.newContext(app ? {viewport: {width: w, height: h}, isMobile: true, hasTouch: true, deviceScaleFactor: 2, colorScheme: t}
                                        : {viewport: {width: w, height: h}, colorScheme: t});
    const BB = HUBS[app ? 'app' : 'computer'].B;
    if (app) await ctx.addCookies([{name: 'parseh_app_key', value: KEY, url: BB}]);
    await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.abort());
    ctx.on('request', r => { const u = r.url(); if (!/^(https?:\/\/127\.0\.0\.1:\d+\/|data:|blob:|about:)/.test(u)) away.push(u); });
    const p = await ctx.newPage();
    p.on('pageerror', e => errs.push(`${tag}: ${e.message}`));
    await p.goto(BB + PATH0);
    await p.evaluate(x => { try { localStorage.setItem('parseh_theme', x); if (window.ParsehPrefs) ParsehPrefs.themeChanged(x);
      if (window.Parseh && Parseh.theme) Parseh.theme.apply(); } catch (_e) {} }, t);
    await p.waitForFunction(x => document.documentElement.getAttribute('data-theme') === x, t, {timeout: 8000}).catch(() => {});
    const drawn = await p.evaluate(() => [document.documentElement.getAttribute('data-theme'), getComputedStyle(document.body).backgroundColor]);
    const lum = (drawn[1].match(/\d+/g) || [255, 255, 255]).slice(0, 3).reduce((a, b) => a + +b, 0) / 3;
    ok(drawn[0] === t && (lum < 100) === (t === 'dark'), `${tag}: drawn ${t} (${drawn.join(', ')})`);
    await p.waitForFunction(() => window.ParsehDictLink && document.querySelector('.tx-c'), null, {timeout: 15000}).catch(() => {});
    // the reader's decision (lib/glossdoubt.py unsure): a sure chunk's record and a reviewed one's are no mark
    const unsure = await p.locator('.tx-doubt').evaluateAll(l => l.map(e => e.querySelector('.tx-fa').textContent + ' | ' + e.title));
    ok(unsure.length === 1 && /^dorme\. \| .*name none of its words/.test(unsure[0]), `${tag}: only the chunk Parseh was not sure of is marked, with its reason (${JSON.stringify(unsure)})`);
    const c = p.locator('.tx-c', {hasText: 'dorme.'}).first();
    if (app) await c.tap(); else await c.click();
    const sheetSays = await p.locator('.tx-sheet:not([hidden])').innerText();
    ok(/dormire to sleep/.test(sheetSays) && !/\\dw/.test(sheetSays), `${tag}: the sheet has the chunk's vocabulary line, drawn (${JSON.stringify(sheetSays)})`);
    ok(/not sure of this gloss: .*name none of its words/.test(sheetSays), `${tag}: and why Parseh was not sure, in words a finger can reach`);
    const link = p.locator('.tx-sheet:not([hidden]) .pz-dictlink').first();
    await link.waitFor({timeout: 10000}).catch(() => {});
    ok(await link.count() === 1, `${tag}: the chunk's sheet has "Open in the Dictionary"`);
    if (!(await link.count())) { await ctx.close(); continue; }
    const href = await link.getAttribute('href'), u = new URL(href, BB);
    ok(u.pathname === '/dictionary/it/' && u.searchParams.get('q') === 'dorme' && u.searchParams.get('s') === 'Il gatto dorme.' &&
       u.searchParams.get('at') === '9', `${tag}: its address: the chunk, its sentence, its place (${decodeURIComponent(u.search)})`);
    // a chunk of two words: a row a word, each with its own place in the sentence, never the chunk
    const two = p.locator('.tx-c', {hasText: 'Il gatto'}).first();
    if (app) await two.tap(); else await two.click();
    await p.locator('.tx-sheet:not([hidden]) .pz-dictlink').first().waitFor({timeout: 10000}).catch(() => {});
    const each = await p.locator('.tx-sheet:not([hidden]) .pz-dictlink').evaluateAll(l => l.map(a => { const u = new URL(a.href); return u.searchParams.get('q') + '@' + u.searchParams.get('at'); }));
    ok(each.join(' ') === 'Il@0 gatto@3', `${tag}: "Il gatto": a link a word (${each.join(' ')})`);
    if (app) await c.tap(); else await c.click();
    await link.waitFor({timeout: 10000}).catch(() => {});
    if (!app) {
      ok(await link.getAttribute('target') === '_blank', `${tag}: a new tab on a computer`);
    } else {
      await link.tap();
      await p.locator('.pz-dlsheet iframe').waitFor({timeout: 10000}).catch(() => {});
      const src = await p.locator('.pz-dlsheet iframe').getAttribute('src').catch(() => '');
      ok(src === href + '&frame=sheet', `${tag}: the Dictionary in the sheet, frame=sheet in its address`, src);
      await p.locator('.pz-dlsheet [data-pz-dlback]').tap().catch(() => {});
      await sleep(300);
      ok(!(await p.locator('.pz-dlsheet').count()) && await p.locator('.tx-sheet:not([hidden])').count() === 1,
         `${tag}: "← Back to the text" closes it, the chunk's sheet still open`);
    }
    await ctx.close();
  }
  ok(!errs.length, 'no page error', errs.join(' | '));
  ok(!away.length, 'nothing asked off this computer', away.slice(0, 3).join(' '));
} finally {
  await br.close();
  for (const h of Object.values(HUBS)) { try { h.hub.kill('SIGTERM'); } catch (_e) {} await h.hub.status; }
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
console.log(`\ntexts_dictlink: ${passed} checks passed${failed ? ', ' + failed + ' FAILED' : ''}`);
console.log('COUNTS ' + JSON.stringify({passed, failed, skipped: 0}));
Deno.exit(failed ? 1 : 0);
