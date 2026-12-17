// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_few.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// A PAIR WITH FEW SENTENCES SAYS SO (a0.8.0, after the second evaluation, workstream 4), driven on the real hub
// (tests/words_harness.py's tree) with two fixture packs: Hindi-English under the line (18 of the 20 words of levels
// 1-3 with three sentences or more) and the harness's Italian-English with its figures set over it (20 of 20):
//
//  a) on a computer: the Hindi pair's page says it, with its figures and the reason, above the Study button;
//     the Italian pair's says nothing.  Hindi's sentences are also getfreq.thin (most of their words tie, a
//     corpus of 600 forms of one sentence each): the page says THAT (the build gets the frequency list and the
//     dictionary first) without the word "few", which is the few-sentences line's alone (the brief's W4)
//  b) the same with the pages in the app mode at 390px (the parseh_app cookie), served by the computer
//  c) ON A DEVICE (the real app mode: PARSEH_APP and its key) whose Hindi pack came from a computer, put in place
//     by the device's own installer (wordjobs.install, what lib/syncpacks.py calls when a sync brings one): the
//     same line under "Ready, built on <computer> and fetched", nothing that only serves a build, and the Italian
//     pair says nothing.  The pack brought by a REAL sync between two installs: tests/app_words_pack.mjs
//  d) nothing went wrong: no page error, the checkout's config/ as it was
// The rule's unit half is tests/test_words_few.py (and test_sync_packs.py, through syncpacks.after_pull).
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-words-few-'});
const td = new TextDecoder();
let passed = 0;
const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); passed++; console.log('  ok', m); };
const eq = (a, b, m) => {
  if (JSON.stringify(a) !== JSON.stringify(b)) throw Error(`FAIL: ${m}\n     got  ${JSON.stringify(a)}\n     want ${JSON.stringify(b)}`);
  passed++;
  console.log('  ok', m);
};
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
function freePort() { const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const p = l.addr.port; l.close(); return p; }
function drain(stream, sink) {
  (async () => { const r = stream.pipeThrough(new TextDecoderStream()).getReader();
    for (;;) { const {value, done} = await r.read(); if (done) break; sink.push(value); } })();
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36';
// the harness's tree, then this test's two changes to it (in the temporary tree only)
const SHAPE = `
import sys, json, sqlite3
from pathlib import Path
tmp = Path(sys.argv[2])
sys.path.insert(0, "tests")
import words_harness
words_harness.point(tmp)
import corpus
import wordpack
from test_words_few import pack, UNDER, OVER
# Hindi's sentences, getfreq.thin: 600 forms of one sentence each, every rank a tie (as the harness's Catalan)
c = corpus.create(corpus.path_for("hi", "en"))
c.execute("INSERT OR REPLACE INTO meta VALUES ('pairs', '12')")
c.executemany("INSERT INTO df (word, n) VALUES (?, 1)", [("w%d" % i,) for i in range(600)])
c.commit(); c.close()
pack(wordpack.path_for("hi", "en"), "hi", "en", UNDER)       # under the line: 18 of 20 (90 %)
# the harness's Italian pack, its meta's figures set over the line: 20 of 20 (100 %)
c = sqlite3.connect(wordpack.path_for("it", "en"))
c.execute("UPDATE meta SET value = ? WHERE key = 'bands'", (json.dumps(
    [{"level": 1, "words": 8, "usable": 8}, {"level": 2, "words": 6, "usable": 6}, {"level": 3, "words": 6, "usable": 6},
     {"level": 4, "words": 30, "usable": 0}]),))
c.commit(); c.close()
`;

const configBefore = (await run(PY, ['-c', OWN])).out;
const built = await run(PY, ['tests/words_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
const shaped = await run(PY, ['-c', SHAPE, 'x', TMP]);
if (shaped.code) throw Error('the tree could not be shaped:\n' + shaped.err + shaped.out);
const log = [];
const PORT = freePort();
const hub = new Deno.Command(PY, {args: ['tests/words_harness.py', 'serve', TMP, String(PORT)], cwd: root, stdout: 'piped', stderr: 'piped'}).spawn();
drain(hub.stdout, log); drain(hub.stderr, log);
const B = `http://127.0.0.1:${PORT}`;
for (const t = Date.now();;) {
  try { const r = await fetch(B + '/__activity'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
  if (Date.now() - t > 90000) throw Error('the hub did not start:\n' + log.join(''));
  await sleep(250);
}
const KNOWN = [/\/mt\/(en-en|engine)\/meta\.json/, /Failed to load resource: the server responded with a status of 404/];
const errors = [];
function watch(page, label) {
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
  page.on('response', r => { if (r.status() >= 400 && r.status() !== 404) errors.push(`${label}: ${r.status()} ${r.request().method()} ${r.url()}`); });
}
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: true});
}
async function until(f, ms = 10000, what = '') {
  const t = Date.now();
  for (;;) { const v = await f(); if (v) return v; if (Date.now() - t > ms) throw Error('FAIL: timed out waiting for ' + what); await sleep(100); }
}
let browser, failure, device;
async function ctxOf(phone) {
  const opts = phone ? {viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: ANDROID}
    : {viewport: {width: 1280, height: 800}};
  const ctx = await browser.newContext(opts);
  const mode = phone ? 'mobile' : 'browser';
  await ctx.addCookies([{name: 'parseh_mode', value: mode, url: B}]);
  await ctx.addInitScript(m => { try { localStorage.setItem('parseh_mode', m); } catch (e) {} }, mode);
  if (phone) {
    // the app mode, as words_door.mjs shows it to the pages: the cookie `parseh_app` its server sets
    await ctx.addInitScript(() => {
      const d = Object.getOwnPropertyDescriptor(Document.prototype, 'cookie');
      Object.defineProperty(document, 'cookie', {configurable: true, set(v) { d.set.call(document, v); },
        get() { const c = d.get.call(document); return c + (c ? '; ' : '') + 'parseh_app=android'; }});
    });
  }
  return ctx;
}
async function open(ctx, path, label) {
  const page = await ctx.newPage();
  watch(page, label || path);
  await page.goto(B + path);
  return page;
}
// what only serves a build (lib/words.js status() and sourcesCard()): never on a device's pages (the brief's 6.1)
const BUILD_ONLY = ['[data-wd-build]', '[data-wd-build-freq]', '[data-wd-build-dict]', '[data-get-corpus]', '[data-get-again]',
                    '[data-get-again-failed]', '[data-corpus-collections]', '[data-wd-freq-get]', '[data-wd-dict-get]'];
const sideways = page => page.evaluate(() => document.scrollingElement.scrollWidth - innerWidth);

try {
browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
for (const phone of [false, true]) {
  const where = phone ? 'the app pages at 390px, served by the computer' : 'computer';
  console.log((phone ? 'b' : 'a') + ') ' + where);
  const ctx = await ctxOf(phone);
  const hi = await open(ctx, '/words/hi-en/', where + ' hi-en');
  await hi.waitForSelector('[data-status]');
  const line = hi.locator('[data-status] [data-few-sentences]');
  eq(await line.count(), 1, where + ': the Hindi pair says it has few sentences');
  const text = (await line.textContent()).replace(/\s+/g, ' ');
  console.log('     ' + text);
  assert(/18 of the 20 words of levels 1 to 3 \(90 %\) have three sentences or more/.test(text), where + ': with its figures: ' + text);
  assert(/Few sentences in Hindi with a translation are free to use/.test(text), where + ': and the reason, in plain words');
  assert(await line.isVisible(), where + ': the line is shown');
  // before study starts: the line is on the pair's page in the pack's card, which a note brings up beside the Study
  // card -- the Study card first, then Your words, then the pack's card when it says something, then the levels (a0.8.5
  // UI review, D1: it was above the Study button)
  const study = hi.locator('[data-study]');
  // a pair under the line can still be studied: the Study button is there, and the line comes before the levels
  eq(await study.count() > 0, true, where + ': the pair page has its Study button');
  const levels = hi.locator('[data-wd-levels-card]');
  if (await levels.count())
    eq(await line.evaluate((l, s) => !!(l.compareDocumentPosition(s) & Node.DOCUMENT_POSITION_FOLLOWING),
      await levels.first().elementHandle()), true, where + ': above the levels');
  eq(await line.evaluate((l, s) => !!(l.compareDocumentPosition(s) & Node.DOCUMENT_POSITION_PRECEDING),
    await study.first().elementHandle()), true, where + ': after the Study card (D1)');
  // ONE WORD FOR ONE THING (W4): Hindi's sentences are also getfreq.thin -- most of their words tie -- and the page
  // says that (the build gets the frequency list and the dictionary first) in other words than the line's
  const tie = hi.locator('[data-status] [data-wd-build-freq], [data-status] [data-wd-build-dict]');
  eq(await tie.count(), 2, where + ': Hindi\'s sentences tie most words: the build gets the list and the dictionary first');
  // the frequency list's line says its size before the button is pressed (lib/getfreq.py FILES: hi_full.txt, 437,828
  // bytes), as Settings -> Reading help says it: one size function for both (the UI review's finding 15)
  eq((await hi.locator('[data-status] [data-wd-build-freq]').textContent()).match(/gets the frequency list for Hindi \(([^)]*)\)/)?.[1],
     '438 KB', where + ': the frequency list\'s line says its size');
  const freqRow = hi.locator('[data-wd-freq]');
  if (await freqRow.count()) eq(await freqRow.getAttribute('data-freq'), 'none', where + ': the frequency list\'s row is the thin pair\'s');
  for (const t of [...await tie.allTextContents(), ...await freqRow.allTextContents()])
    assert(!/\bfew\b/i.test(t), where + ': getfreq.thin said without the line\'s word "few": ' + t.replace(/\s+/g, ' ').slice(0, 90) + '…');
  if (phone) eq(await sideways(hi), 0, where + ': nothing sideways');
  await shot(hi, phone ? 'a-few-phone' : 'a-few-desk');
  await hi.close();
  const it = await open(ctx, '/words/it-en/', where + ' it-en');
  await it.waitForSelector('[data-status] [data-pack-state]');
  eq(await it.locator('[data-few-sentences]').count(), 0, where + ': the Italian pair, over the line, says nothing');
  await it.close();
  await ctx.close();
}

console.log('c) on a device whose pack came from a computer');
{
  // the Hindi pack as a device holds it after a sync brought it: put in place by the device's own installer,
  // wordjobs.install, with what lib/syncpacks.py _install passes it (the computer's name and id, and made_at: the
  // computer's file time, a float)
  const fetched = await run(PY, ['-c', `
import os, shutil, sys
from pathlib import Path
sys.path.insert(0, "tests")
import words_harness
words_harness.point(Path(sys.argv[1]))
import wordjobs, wordpack
src = wordpack.path_for("hi", "en")
sent = str(Path(sys.argv[1]) / "hi-en.sent.db")
shutil.copyfile(src, sent)
wordjobs.install(sent, "hi", "en", built_on="The study computer", built_by="f".ljust(32, "0"),
                 made_at=os.path.getmtime(src))
os.unlink(sent)
`, TMP]);
  if (fetched.code) throw Error('the pack could not be marked fetched:\n' + fetched.err);
  const KEY = 'k'.repeat(40);
  const DPORT = freePort();
  device = new Deno.Command(PY, {args: ['tests/words_harness.py', 'serve', TMP, String(DPORT)], cwd: root, stdout: 'piped',
    stderr: 'piped', env: Object.assign({}, Deno.env.toObject(), {PARSEH_APP: 'android', PARSEH_APP_KEY: KEY})}).spawn();
  drain(device.stdout, log); drain(device.stderr, log);
  const D = `http://127.0.0.1:${DPORT}`;
  for (const t = Date.now();;) {
    try { const r = await fetch(D + '/__activity', {headers: {cookie: 'parseh_app_key=' + KEY}}); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
    if (Date.now() - t > 90000) throw Error('the device did not start:\n' + log.join(''));
    await sleep(250);
  }
  const ctx = await browser.newContext({viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true,
                                        userAgent: ANDROID});
  await ctx.addCookies([{name: 'parseh_mode', value: 'mobile', url: D}, {name: 'parseh_app_key', value: KEY, url: D}]);
  const where = 'device';
  const hi = await ctx.newPage();
  watch(hi, 'device hi-en');
  await hi.goto(D + '/words/hi-en/');
  await hi.waitForSelector('[data-status] [data-pack-state]');
  const st = (await hi.locator('[data-status] [data-pack-state]').first().textContent()).replace(/\s+/g, ' ');
  assert(/^Ready, built on The study computer and fetched/.test(st), where + ': the pack came from a computer: ' + st);
  // a device offers no build, nor anything that only serves one, though Hindi's sentences are here (the reading
  // help's) and would draw them on a computer (a) above)
  for (const sel of BUILD_ONLY) eq(await hi.locator(sel).count(), 0, where + ': no ' + sel + ' (a device builds nothing)');
  const line = hi.locator('[data-status] [data-few-sentences]');
  eq(await line.count(), 1, where + ': the Hindi pair says it has few sentences');
  const text = (await line.textContent()).replace(/\s+/g, ' ');
  assert(/18 of the 20 words of levels 1 to 3 \(90 %\) have three sentences or more/.test(text), where + ': with its figures');
  assert(/Few sentences in Hindi with a translation are free to use/.test(text), where + ': and the reason');
  const study = hi.locator('[data-study]');
  // the pack's card after the Study card (a0.8.5, the UI review D1), before the levels
  eq(await study.count() > 0 && await line.evaluate((l, s) => !!(l.compareDocumentPosition(s) & Node.DOCUMENT_POSITION_PRECEDING),
    await study.first().elementHandle()), true, where + ': after the Study card (D1)');
  eq(await sideways(hi), 0, where + ': nothing sideways');
  await shot(hi, 'c-few-device');
  await hi.close();
  const it = await ctx.newPage();
  watch(it, 'device it-en');
  await it.goto(D + '/words/it-en/');
  await it.waitForSelector('[data-status] [data-pack-state]');
  eq(await it.locator('[data-few-sentences]').count(), 0, where + ': the Italian pair, over the line, says nothing');
  for (const sel of BUILD_ONLY) eq(await it.locator(sel).count(), 0, where + ': Italian: no ' + sel);
  await ctx.close();
}

console.log('d) nothing went wrong');
eq(errors, [], 'no page error');
eq(log.join('').match(/Traceback[^]*/)?.[0] || '', '', 'no traceback from the server');
} catch (e) {
  failure = e;
} finally {
  await browser?.close();
  try { hub.kill('SIGTERM'); } catch (_) {}
  await hub.status;
  if (device) { try { device.kill('SIGTERM'); } catch (_) {} await device.status; }
  const configAfter = (await run(PY, ['-c', OWN])).out;
  if (configAfter !== configBefore && !failure) failure = Error('FAIL: the checkout\'s config/ changed');
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
if (failure) { console.log(failure.message || failure); console.log(`${passed} passed, 1 failed`); Deno.exit(1); }
console.log(`${passed} passed`);
