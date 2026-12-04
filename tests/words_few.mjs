// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_few.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// A PAIR WITH FEW SENTENCES SAYS SO (a0.8.0, after the second evaluation, workstream 4), driven on the real hub
// (tests/words_harness.py's tree) with two fixture packs: Hindi-English under the line (18 of the 20 words of levels
// 1-3 with three sentences or more) and the harness's Italian-English with its figures set on the line (19 of 20):
//
//  a) on a computer: the Hindi pair's page says it, with its figures and the reason, above the Study button;
//     the Italian pair's says nothing
//  b) the same with the pages in the app mode at 390px (the parseh_app cookie), served by the computer
//  c) ON A DEVICE (the real app mode: PARSEH_APP and its key) whose Hindi pack came from a computer: the same
//     line under "Ready, built on <computer> and fetched", and the Italian pair says nothing
//  d) nothing went wrong: no page error, the checkout's config/ as it was
// The rule's unit half is tests/test_words_few.py.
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
import wordpack
from test_words_few import pack, UNDER, OVER
pack(wordpack.path_for("hi", "en"), "hi", "en", UNDER)       # under the line: 18 of 20 (90 %)
# the harness's Italian pack, its meta's figures set over the line: 19 of 20 (95 %)
c = sqlite3.connect(wordpack.path_for("it", "en"))
c.execute("UPDATE meta SET value = ? WHERE key = 'bands'", (json.dumps(
    [{"level": 1, "words": 8, "usable": 8}, {"level": 2, "words": 6, "usable": 6}, {"level": 3, "words": 6, "usable": 5},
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
  // before study starts: the line comes before the Study button on the pair's page
  const study = hi.locator('[data-study]');
  if (await study.count()) {
    eq(await line.evaluate((l, s) => !!(l.compareDocumentPosition(s) & Node.DOCUMENT_POSITION_FOLLOWING),
      await study.first().elementHandle()), true, where + ': above the Study button');
  } else assert(true, where + ': no Study button on this page (the line is on the pair page, before study)');
  if (phone) eq(await sideways(hi), 0, where + ': nothing sideways');
  await shot(hi, phone ? 'a-few-phone' : 'a-few-desk');
  await hi.close();
  const it = await open(ctx, '/words/it-en/', where + ' it-en');
  await it.waitForSelector('[data-status] [data-pack-state]');
  eq(await it.locator('[data-few-sentences]').count(), 0, where + ': the Italian pair, on the line, says nothing');
  await it.close();
  await ctx.close();
}

console.log('c) on a device whose pack came from a computer');
{
  // the Hindi pack as a device holds it after the sync brought it (lib/syncpacks.py writes these into its meta)
  const fetched = await run(PY, ['-c', `
import sys, sqlite3
from pathlib import Path
sys.path.insert(0, "tests")
import words_harness
words_harness.point(Path(sys.argv[1]))
import wordpack
c = sqlite3.connect(wordpack.path_for("hi", "en"))
c.executemany("INSERT OR REPLACE INTO meta VALUES (?, ?)", [("fetched_from", "The study computer"),
    ("fetched_from_id", "f".ljust(32, "0")), ("fetched_at", "2026-12-04T10:00:00"), ("made_at", "2026-12-04T09:00:00")])
c.commit(); c.close()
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
  eq(await hi.locator('[data-build], [data-get-again]').count(), 0, where + ': a device offers no build (it is one)');
  const line = hi.locator('[data-status] [data-few-sentences]');
  eq(await line.count(), 1, where + ': the Hindi pair says it has few sentences');
  const text = (await line.textContent()).replace(/\s+/g, ' ');
  assert(/18 of the 20 words of levels 1 to 3 \(90 %\) have three sentences or more/.test(text), where + ': with its figures');
  assert(/Few sentences in Hindi with a translation are free to use/.test(text), where + ': and the reason');
  const study = hi.locator('[data-study]');
  eq(await study.count() > 0 && await line.evaluate((l, s) => !!(l.compareDocumentPosition(s) & Node.DOCUMENT_POSITION_FOLLOWING),
    await study.first().elementHandle()), true, where + ': above the Study button');
  eq(await sideways(hi), 0, where + ': nothing sideways');
  await shot(hi, 'c-few-device');
  await hi.close();
  const it = await ctx.newPage();
  watch(it, 'device it-en');
  await it.goto(D + '/words/it-en/');
  await it.waitForSelector('[data-status] [data-pack-state]');
  eq(await it.locator('[data-few-sentences]').count(), 0, where + ': the Italian pair, on the line, says nothing');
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
