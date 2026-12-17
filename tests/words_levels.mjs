// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { Buffer } from 'node:buffer';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_levels.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// WHERE THE WORDS DOOR'S LEVELS COME FROM (a0.8.0, lane I: lib/wordlevels.py, lib/getfreq.py), DRIVEN on the real
// hub (tests/words_levels_harness.py: tests/words_harness.py's tree, a German-English pack with two big bands, and
// a local stand-in of the frequency lists' source), with a mouse at 1280x800 and then a finger at 390x844 in the
// APP MODE (PARSEH_APP=android, the launch key as its cookie):
//
//  a) A PAIR WITH NEITHER: Level 1 .. Level 3, "They are not CEFR levels", ranked by the sentences, "Get the
//     frequency list" with its size, "Import a CEFR list…"
//  b) IMPORT A CEFR LIST: a file picked on the page (a header, two refused lines, a word only the form matches):
//     the sheet says the lines read, the words kept, how many the pack holds and each refused line; the bands are
//     then "Level 1 · A1", "Level 2 · B1", the thin third keeps its plain name; the pack is NOT behind for it;
//     corpus/de.cefr.txt is the list, one per language
//  c) REMOVE THE LIST: asked first; the names go and the file with them
//  d) GET THE FREQUENCY LIST: the size and the room said before; the real download from the stand-in; the list
//     here in the source's order with its counts left out; the pack is then behind, and says why
//  e) SETTINGS: the reading help knows the list (its status), and the mobile Settings' German card has its row
//  f) THE APP MODE AT 390px: the pair's page (no frequency list's row: a device never builds), a list imported
//     again by a finger, its names; nothing sideways and
//     every control 48 px
//  g) NOTHING WENT WRONG: no page error, no traceback, the checkout's config/ as it was
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-wlevels-'});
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
const KEY = 'k'.repeat(40);
const configBefore = (await run(PY, ['-c', OWN])).out;
const built = await run(PY, ['tests/words_levels_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);

const log = [];
let hub = null, B = '';
async function start(env) {
  const port = freePort();
  hub = new Deno.Command(PY, {args: ['tests/words_levels_harness.py', 'serve', TMP, String(port)], cwd: root,
    stdout: 'piped', stderr: 'piped', env: env || {}}).spawn();
  drain(hub.stdout, log); drain(hub.stderr, log);
  B = `http://127.0.0.1:${port}`;
  const headers = env && env.PARSEH_APP ? {Cookie: 'parseh_app_key=' + KEY} : {};
  for (const t = Date.now();;) {
    try { const r = await fetch(B + '/__activity', {headers}); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
    if (Date.now() - t > 90000) throw Error('the hub did not start:\n' + log.join(''));
    await sleep(250);
  }
}
async function stop() {
  try { hub.kill('SIGTERM'); await hub.status; } catch (_) {}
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
let appCookie = {};
async function api(path, body) {
  const r = await fetch(B + path, body ? {method: 'POST', headers: {'Content-Type': 'application/json', ...appCookie}, body: JSON.stringify(body)}
    : {headers: appCookie});
  return {status: r.status, json: await r.json().catch(() => null)};
}
async function until(f, ms = 10000, what = '') {
  const t = Date.now();
  for (;;) { const v = await f(); if (v) return v; if (Date.now() - t > ms) throw Error('FAIL: timed out waiting for ' + what); await sleep(100); }
}
async function exists(p) { try { await Deno.stat(p); return true; } catch (_) { return false; } }
const sideways = page => page.evaluate(() => document.scrollingElement.scrollWidth - innerWidth);
const names = page => page.locator('[data-levels] .wd-rname').allTextContents();
const levelsSaid = page => page.locator('[data-levels-said]').textContent();
const packState = page => page.locator('[data-pack-state]').getAttribute('data-pack-state');
const bin = Deno.env.get('CHROME_BIN');
let browser, failure;

// the list a person picks: a header, band 1 in A1 (one word written as its plural form, upper case), band 2 mostly
// B1, three of band 3 (too few to name it), a word the pack lacks, a line without a level and one with two
const LIST = ['Wort;Niveau', ...Array.from({length: 25}, (_, i) => (i === 3 ? 'A1W3EN' : 'a1w' + i) + ';A1'),
  ...Array.from({length: 16}, (_, i) => 'b1w' + i + ';B1'), ...Array.from({length: 6}, (_, i) => 'b1w' + (16 + i) + ';A2'),
  'c1w0;C1', 'c1w1;C1', 'c1w2;B2', 'fehlt;A1', 'kaputt', 'doppelt;A1;B2'].join('\n') + '\n';
async function importList(page) {
  await page.locator('[data-wd-cefr-file]').setInputFiles({name: 'goethe-a1-b1.csv', mimeType: 'text/csv',
    buffer: Buffer.from(LIST, 'utf-8')});
  await page.waitForSelector('[data-wd-cefr-result]');
  const said = await page.locator('[data-wd-cefr-result] [data-said]').textContent();
  const refused = await page.locator('[data-wd-cefr-result] [data-refused] li').allTextContents();
  await page.locator('[data-wd-cefr-done]').click();
  await until(async () => (await names(page)).some(n => / · /.test(n)), 8000, 'the named levels');
  return {said, refused};
}

try {
browser = await chromium.launch({executablePath: bin, headless: true});
await start();

/* ====== a) neither ====== */
console.log('a) a pair with neither list');
const desk = await browser.newContext({viewport: {width: 1280, height: 800}});
await desk.addCookies([{name: 'parseh_mode', value: 'browser', url: B}]);
let page = await desk.newPage();
watch(page, 'desk pair');
await page.goto(B + '/words/de-en/');
await page.waitForSelector('[data-wd-sources]');
// FOLDED ON A COMPUTER TOO (a0.8.5, the UI review D3): a click opens it, and it stays open while the page is
eq(await page.locator('details[data-wd-sources]').evaluate(d => d.open), false, 'on a computer the card is folded');
await page.locator('details[data-wd-sources] > summary').click();
eq(await page.locator('details[data-wd-sources]').evaluate(d => d.open), true, 'a click opens it');
eq(await names(page), ['Level 1', 'Level 2', 'Level 3'], 'the levels are Level 1 to Level 3');
assert(/They are not CEFR levels\./.test(await levelsSaid(page)), 'and say they are not CEFR levels');
eq(await page.locator('[data-wd-freq]').getAttribute('data-freq'), 'none', 'no frequency list here');
assert(/ranked by how many sentences hold each/.test(await page.locator('[data-wd-freq]').textContent()), 'ranked by the sentences');
eq(await page.locator('[data-wd-freq-get]').textContent(), 'Get the frequency list · 1 KB…', 'Get it says its size');
eq(await page.locator('[data-wd-cefr-import]').evaluate(l => l.firstChild.textContent), 'Import a CEFR list…', 'Import a CEFR list… is offered');
eq(await page.locator('[data-wd-cefr-remove]').count(), 0, 'and nothing to remove');
eq(await packState(page), 'current', 'the pack is current');
await shot(page, 'a-neither');

/* ====== b) import ====== */
console.log('b) import a CEFR list');
const got = await importList(page);
eq(got.said, 'Read 53 lines of goethe-a1-b1.csv: 51 words kept, 50 of them words of this pair’s pack. 2 lines refused:',
   'the sheet says what was read, kept, matched and refused');
eq(got.refused, ['line 53: “kaputt” — no level A1 to C2', 'line 54: “doppelt;A1;B2” — two levels (A1, B2)'],
   'each refused line with its number and why');
eq(await names(page), ['Level 1 · A1', 'Level 2 · B1', 'Level 3'], 'band 1 is A1, band 2 B1 (16 of 22), the thin third plain');
assert(/come from your own list for German/.test(await levelsSaid(page)), 'the levels say the names are from your own list');
assert(/goethe-a1-b1\.csv/.test(await page.locator('[data-wd-cefr]').textContent()) &&
       /51 words, 50 of them in this pack/.test(await page.locator('[data-wd-cefr]').textContent()), 'the card names the list and its counts');
eq(await packState(page), 'current', 'a CEFR list puts the pack behind nothing: it moves no word');
const cefrFile = `${TMP}/corpus/de.cefr.txt`;
const kept = await Deno.readTextFile(cefrFile);
assert(/^# CEFR list imported from goethe-a1-b1\.csv on \d{4}-\d{2}-\d{2}\n/.test(kept) && kept.includes('a1w0\tA1\n') &&
       kept.includes('A1W3EN\tA1\n') && !kept.includes('kaputt'), 'corpus/de.cefr.txt holds the list as read');
const sameLang = await api('/words/api/state?code=de&gloss=en');
eq(sameLang.json.level_names, {'1': 'A1', '2': 'B1'}, 'the state carries the names');
await shot(page, 'b-imported');

/* ====== c) remove ====== */
console.log('c) remove the list');
await page.locator('[data-wd-cefr-remove]').click();
await page.locator('[data-wd-cefr-remove-go]').click();
await until(async () => (await names(page))[0] === 'Level 1', 8000, 'the plain names');
eq(await names(page), ['Level 1', 'Level 2', 'Level 3'], 'the names are gone');
assert(/They are not CEFR levels\./.test(await levelsSaid(page)), 'and the levels say so again');
assert(!(await exists(cefrFile)), 'the file is gone');

/* ====== d) get the frequency list ====== */
console.log('d) get the frequency list');
await page.locator('[data-wd-freq-get]').click();
await page.waitForSelector('[data-wd-freq-go]');
const sheetText = await page.locator('.wd-sheet-body').textContent();
assert(/A frequency list for German: 1 KB will be downloaded/.test(sheetText), 'the sheet says the size before');
assert(/This computer has .* free\./.test(sheetText), 'and the room left');
assert(/CC BY-SA 4\.0/.test(sheetText), 'and its licence');
await page.locator('[data-wd-freq-go]').click();
await until(async () => (await page.locator('[data-wd-freq]').getAttribute('data-freq').catch(() => '')) === 'here', 15000, 'the list here');
eq(await Deno.readTextFile(`${TMP}/corpus/de.freq.txt`), 'der\ndie\nund\ntom\na1w0\nb1w0\n', 'the list is the source\'s words in order, the counts left out');
eq(await packState(page), 'behind', 'the pack is now behind');
assert(/a frequency list was installed after the pack was built/.test(await page.locator('[data-pack-state]').textContent()), 'and says why');
assert(/6 words/.test(await page.locator('[data-wd-freq]').textContent()), 'the card says the list is here');
eq(await page.locator('[data-wd-freq-get]').count(), 0, 'and offers no second Get');
await shot(page, 'd-freq');
await page.close();

/* ====== e) settings ====== */
console.log('e) Settings know it');
const st = await api('/lookup/api/status', {});
const de = st.json.languages.find(l => l.code === 'de');
eq([de.freq.have, de.freq.words], [true, 6], 'the reading help\'s status has the German list');
assert(st.json.credits.freq && /FrequencyWords/.test(st.json.credits.freq.who), 'with its credit');
const licences = await (await fetch(B + '/licences/')).text();
assert(/Words: frequency lists/.test(licences) && /hermitdave\/FrequencyWords/.test(licences), '/licences/ names the source');
await desk.close();
await stop();

/* ====== f) the app mode at 390px ====== */
console.log('f) the app mode at 390px');
await start({PARSEH_APP: 'android', PARSEH_APP_KEY: KEY});
appCookie = {Cookie: 'parseh_app_key=' + KEY};
const phone = await browser.newContext({viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: ANDROID});
await phone.addCookies([{name: 'parseh_app_key', value: KEY, url: B}, {name: 'parseh_mode', value: 'mobile', url: B}]);
page = await phone.newPage();
watch(page, 'app pair');
await page.goto(B + '/words/de-en/');
await page.waitForSelector('[data-wd-sources]');
assert(await page.evaluate(() => document.documentElement.hasAttribute('data-app')), 'the page is in the app mode');
// a device never builds (a0.8.0, lane D): the frequency list serves a build only, so its row is not shown there
eq(await page.locator('[data-wd-freq]').getAttribute('data-freq'), 'device', 'the frequency list\'s row is not shown on a device');
eq(await page.locator('[data-wd-freq-get]').count(), 0, 'and no Get for it');
// the pair's page shorter on a phone (the UI review's finding 17): the card folds there, and a tap opens it
eq(await page.locator('details[data-wd-sources]').evaluate(d => d.open), false, 'on a phone the card is folded');
await page.locator('details[data-wd-sources] > summary').tap();
eq(await page.locator('details[data-wd-sources]').evaluate(d => d.open), true, 'a tap opens it');
const got2 = await importList(page);
assert(/^Read 53 lines/.test(got2.said), 'a list imported by a finger');
eq(await names(page), ['Level 1 · A1', 'Level 2 · B1', 'Level 3'], 'names the levels in the app too');
eq(await sideways(page), 0, 'nothing sideways at 390px');
const small = await page.evaluate(() => {
  const out = [];
  for (const e of document.querySelectorAll('[data-wd-sources] a[href],[data-wd-sources] button,[data-wd-sources] label.wd-btn,[data-wd-sources] input:not([type=hidden])')) {
    if (!e.getClientRects().length) continue;
    const r = e.getBoundingClientRect();
    if (r.width < 47.5 || r.height < 47.5) out.push(e.tagName + ' «' + e.textContent.trim().slice(0, 20) + '» ' + Math.round(r.width) + 'x' + Math.round(r.height));
  }
  return out;
});
eq(small, [], 'every control of the card 48 px');
await shot(page, 'f-app');
const ms = await phone.newPage();
watch(ms, 'app settings');
await ms.goto(B + '/m/settings/reading/');
await ms.waitForSelector('li[data-item="freq:de"]', {state: 'attached', timeout: 15000});
assert(/Frequency list/.test(await ms.locator('li[data-item="freq:de"]').textContent()), 'the mobile Settings\' German card has the list\'s row');
await phone.close();
} catch (e) { failure = e; }

console.log('g) nothing went wrong');
if (browser) await browser.close();
await stop();
await sleep(300);
const fails = [];
try {
  eq(errors, [], 'no page threw or logged an error');
  const said = log.join('');
  assert(!/Traceback/.test(said), 'the server printed no traceback' + (/Traceback/.test(said) ? ': ' + said.slice(said.indexOf('Traceback'), said.indexOf('Traceback') + 600) : ''));
  eq((await run(PY, ['-c', OWN])).out, configBefore, 'the checkout\'s config/ is as it was');
} catch (e) { fails.push(String(e.message || e)); }
console.log('\n' + passed + ' checks passed');
if (failure) console.log(failure.stack || failure);
if (fails.length) console.log('\nFAILED:\n  ' + fails.join('\n  '));
await Deno.remove(TMP, {recursive: true}).catch(() => {});
Deno.exit(failure || fails.length ? 1 : 0);
