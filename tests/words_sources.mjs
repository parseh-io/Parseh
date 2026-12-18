// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_sources.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// THE WORDS DOOR'S SOURCES, PICTURES AND GLOSS HINT, DRIVEN (a0.8.0 review, lane M) on the real hub
// (tests/words_harness.py's tree, with two changes of its own made here: Italian's `mela` has no meaning, only
// its pictogram 2500, and is alone in its topic; and an English pack glossed in PERSIAN), with a mouse at
// 1280x800 and a finger at 390x844 in the app mode:
//
//  a) "THE SENTENCES THE DOOR MAY USE" set on the pair's page to Tatoeba only: a word with no Tatoeba pair is not
//     taught at all (the study page says there is nothing to study), where before it came as a picture card
//  b) back to everything, and "Pictograms as hints" off, cards as flip cards: the word alone still comes as its
//     picture card -- a flashcard with the pictogram on its front (not a Jolly card) -- and Show answer gives it
//  c) A RIGHT-TO-LEFT GLOSS: the Persian translation of a new word's bank cloze has the matching word in colour,
//     and no Hint button is offered for it (a hint that rates Hard), on the computer and in the app at 390px
//  d) NOTHING WENT WRONG: no page error, the checkout's config/ as it was
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-words-src-'});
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
import sys, sqlite3
from pathlib import Path
tmp = Path(sys.argv[2])
sys.path.insert(0, "tests")
import words_harness
words_harness.point(tmp)
import wordpack, words_fixture as F
c = sqlite3.connect(wordpack.path_for("it", "en"))
c.execute("DELETE FROM trans WHERE key = 'mela'")
c.execute("UPDATE word SET gloss = '' WHERE key = 'mela'")
c.execute("DELETE FROM topic WHERE topic = 'noun.food' AND key != 'mela'")
c.commit(); c.close()
(tmp / "arasaac" / "pictograms" / "2500.png").write_bytes(words_harness.PNG)
F.make(wordpack.path_for("en", "fa"), "en", "fa", [
    F.W("dog", 50, [("سگ", "سگ", 3)], pos="noun", gloss="سگ", sents=[
        F.S("The dog sleeps in the garden.", "سگ در باغ می‌خوابد.", "dog", "سگ", "سگ")]),
    F.W("cat", 55, [("گربه", "گربه", 3)], pos="noun", gloss="گربه"),
    F.W("bird", 56, [("پرنده", "پرنده", 3)], pos="noun", gloss="پرنده"),
    F.W("fish", 57, [("ماهی", "ماهی", 3)], pos="noun", gloss="ماهی")]).close()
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
let browser, failure;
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
const cur = page => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
// a setting changed where the learner changes it: the pair page's "Settings of this pair"
async function setting(page, key, value) {
  const row = page.locator(`.wd-settings [data-setting="${key}"]`);
  const box = row.locator('input[type="checkbox"]');
  const resp = page.waitForResponse(r => r.url().endsWith('/words/api/settings') && r.request().method() === 'POST');
  if (await box.count()) await box.setChecked(!!value);
  else await row.locator('select').selectOption(String(value));
  eq((await resp).status(), 200, `setting ${key} = ${value} saved`);
}
const studied = async page => {
  await until(async () => (await cur(page)) || await page.locator('#study-done').isVisible(), 10000, 'an exercise or the end');
  return await cur(page);
};

try {
browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const desk = await ctxOf(false);

console.log('a) the sentences the door may use: Tatoeba only');
{
  const pair = await open(desk, '/words/it-en/', 'pair it-en');
  await pair.waitForSelector('.wd-settings');
  await pair.locator('.wd-settings summary').click();
  await setting(pair, 'direction', 'production');
  await setting(pair, 'lowest_source', '1');
  const st = await open(desk, '/words/it-en/study?topic=noun.food', 'study food, Tatoeba only');
  const r = await studied(st);
  eq(r, null, 'mela has no Tatoeba pair: it is not taught (no exercise drawn)');
  assert(await st.locator('#study-done').isVisible(), 'the study page says there is nothing to study');
  await shot(st, 'a-tatoeba-only');
  await st.close();

  console.log('b) everything again, pictograms as hints off, flip cards: the picture card stays');
  await setting(pair, 'lowest_source', '6');
  await setting(pair, 'pictures', false);
  await setting(pair, 'cards', 'flip');
  await pair.close();
  const st2 = await open(desk, '/words/it-en/study?topic=noun.food', 'study food, pictures off');
  const r2 = await studied(st2);
  eq([r2 && r2.unit, r2 && r2.form, r2 && r2.graded], ['mela', 7, 'self'], 'mela comes as its picture card, a flip card');
  const card = st2.locator('#study-stage .ex-flashcard');
  eq(await card.getAttribute('data-card-type'), 'vocab', 'a flashcard of the vocab kind, not a Jolly card');
  const img = card.locator('.ex-card-front img.ex-card-image');
  assert(/\/arasaac\/2500\.png$/.test(await img.getAttribute('src')), 'the pictogram on the card\'s front');
  assert(await img.evaluate(i => i.complete && i.naturalWidth > 0), 'and its picture is drawn');
  await shot(st2, 'b-picture-card-front');
  await st2.locator('#btn-show').click();
  await st2.waitForSelector('#rating-bar:not([hidden])');
  assert(/mela/.test(await st2.locator('#study-stage, #study-solution').evaluateAll(es => es.map(e => e.innerText).join(' '))),
         'Show answer: the word on the back');
  await shot(st2, 'b-picture-card-back');
  await st2.close();
}

console.log('c) a right-to-left gloss: the matching word in colour');
for (const phone of [false, true]) {
  const ctx = phone ? await ctxOf(true) : desk;
  const where = phone ? 'in the app at 390px' : 'on the computer';
  if (!phone) {
    const pair = await open(ctx, '/words/en-fa/', 'pair en-fa');
    await pair.waitForSelector('.wd-settings');
    await pair.locator('.wd-settings summary').click();
    await setting(pair, 'direction', 'production');
    await pair.close();
    // THE NEXT NEW WORD IS DRAWN (a0.8.5, own books first C): dog, new, is reached by moving the pair's seed --
    // "bread" written as a review due far ahead, more answers behind it each try -- as tests/words_sentence.mjs does
    await Deno.mkdir(`${TMP}/words/en-fa/schedule`, {recursive: true});
    const at = '2026-01-10T09:00:00+00:00';
    for (let k = 1, ok = false; !ok; k++) {
      if (k > 60) throw Error('FAIL: en-fa: no seed drew dog as a bank cloze');
      await Deno.writeTextFile(`${TMP}/words/en-fa/schedule/bread.json`, JSON.stringify({head: 'bread', trans: '', level: 1,
        rank: 40, introduced: at, state: {state: 'review', due: '2099-01-01T09:00:00+00:00', step: 0, interval: 40, ease: 2.5,
        reps: 6, lapses: 0, last_review: at}, history: Array.from({length: k}, () => ({at, rating: 'good', result: 'right',
        before: 'review', form: 2, ref: '', trans: ''}))}));
      const r = await (await fetch(B + '/words/api/next', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({code: 'en', gloss: 'fa', filter: {}})})).json();
      ok = !!(r && r.unit === 'dog' && r.form === 1);
    }
  }
  const st = await open(ctx, '/words/en-fa/study', 'study en-fa ' + where);
  const r = await studied(st);
  eq([r && r.unit, r && r.form], ['dog', 1], where + ': dog, new, as a bank cloze');
  // the gloss line is a block of its own since a0.8.1 (lane D, workstream 4): [data-wd-gloss], in its language and direction
  const hit = st.locator('#study-stage [data-wd-gloss] .seg-colour');
  eq(await st.locator('#study-stage [data-wd-gloss]').evaluate(e => [e.lang, e.dir]), ['fa', 'rtl'], where + ': the Persian gloss line right to left');
  eq(await hit.allTextContents(), ['سگ'], where + ': the Persian gloss word coloured in its line');
  assert(await st.locator('#btn-hint').isHidden(), where + ': no Hint is offered for what the line already shows');
  if (phone) eq(await sideways(st), 0, where + ': nothing sideways');
  await shot(st, phone ? 'c-rtl-gloss-phone' : 'c-rtl-gloss-desk');
  await st.close();
  if (phone) await ctx.close();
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
  const configAfter = (await run(PY, ['-c', OWN])).out;
  if (configAfter !== configBefore && !failure) failure = Error('FAIL: the checkout\'s config/ changed');
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
if (failure) { console.log(failure.message || failure); console.log(`${passed} passed, 1 failed`); Deno.exit(1); }
console.log(`${passed} passed`);
