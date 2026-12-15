// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_outside.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// SENTENCES FROM OUTSIDE TATOEBA, FETCHED FROM THE PAGE (the a0.8.0 improvements' 6.8, lane E), on the real hub
// (tests/outside_harness.py: words_harness.py's tree, the real lib/getcorpus.py, lib/outside/ and lib/wordpack.py,
// and a LOCAL FAKE SERVER for Tatoeba's exports, the stories' archives and Common Voice -- never the network),
// with a mouse at 1280x800 and a finger at 390x844 in the app mode:
//
//  0) SETTINGS, READING HELP: the Spanish-English sentences' size line names each collection with its licence
//  a) "GET THE SENTENCES HERE" lists each collection the pair has, every one ticked, with its licence, its
//     size and where it comes from; leaving Global Voices out lowers the download said and the Get button's
//  b) GET: the pair's page names what came from where -- the stories taken, Common Voice that could not be
//     had and why, Global Voices left out by you -- and Global Voices was never asked for
//  c) the practice pack is built from the page, by the real builder, and names the collection it drew on
//  d) HORNO, whose only usable sentences are a story's, is studied from one on the computer and in the app at
//     390px; the ⓘ sheet credits the story: its title, author, translator, African Storybook, CC BY 3.0, and
//     both texts linked
//  e) "Get the sentences again" (Common Voice failed) remembers the choice: Global Voices still unticked
//  e2) CoVoST, ticked at first (decided), says it is slow; on a computer without its library it is unticked,
//     greyed, and says why; Mizan (a0.8.4) on the Persian pair's page, ticked, sized, and left out; and in Settings
//  e3) SENTENCES FETCHED WITH A COLLECTION WORDS DROPPED (the brief after the second evaluation, workstream 3:
//     Wikivoyage's phrasebooks leave Words): the pair's page says its collections changed and offers to get
//     the sentences again, on the computer and in the app at 390px; neither the page nor the sheet names it
//  e4) A FILE THAT IS NOT THE ONE WRITTEN FOR (the improvements' 6.8: "a file that does not match is not used,
//     and the page says so"): Common Voice's file comes, of its size, with other bytes; got again, the page says
//     it was not used, and none of its sentences was taken
//  f) nothing went wrong: no page error, no traceback, the checkout's config/ as it was
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-words-outside-'});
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

const configBefore = (await run(PY, ['-c', OWN])).out;
const built = await run(PY, ['tests/outside_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
const log = [];
const PORT = freePort();
const hub = new Deno.Command(PY, {args: ['tests/outside_harness.py', 'serve', TMP, String(PORT)], cwd: root, stdout: 'piped', stderr: 'piped'}).spawn();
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

const sheetOf = page => page.locator('.wd-sheet').last();
async function pairPage(ctx) {
  const pair = await open(ctx, '/words/es-en/', 'pair es-en');
  await pair.waitForSelector('[data-status]');
  return pair;
}

try {
browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const desk = await ctxOf(false);

console.log('0) Settings, Reading help: the sentences\' size names the collections and their licences');
{
  const help = await open(desk, '/settings/reading-help/', 'reading help');
  const row = help.locator('[data-row="corpus:es-en"]');
  for (const t = Date.now(); !(await row.count());) {
    const opener = help.locator('[data-open="es"]');
    if (await opener.count()) await opener.click();
    if (Date.now() - t > 15000) throw Error('FAIL: no row for the Spanish-English sentences');
    await sleep(200);
  }
  const text = (await row.innerText()).replace(/\s+/g, ' ');
  assert(/MB of the download from African Storybook \(CC BY 3\.0\), Global Voices \(CC BY 3\.0\), Mozilla Common Voice \(CC0\), for the Words door/.test(text),
         'the collections, each with its licence, sized apart: ' + text);
  await help.close();
}

console.log('a) the collections are listed, every one ticked, with its licence and its size');
let pair = await pairPage(desk);
{
  await pair.locator('[data-get-corpus]').click();
  const sh = sheetOf(pair);
  await sh.locator('[data-collections]').waitFor();
  const boxes = await sh.locator('[data-coll]').evaluateAll(bs => bs.map(b => [b.dataset.coll, b.checked, b.disabled]));
  eq(boxes, [['storybooks', true, false], ['globalvoices', true, false], ['commonvoice', true, false]],
     'the stories, Global Voices and Common Voice, in the order they are drawn from, each ticked');
  const labels = await sh.locator('.wd-coll').allInnerTexts();
  assert(/African Storybook \(CC BY 3\.0\)/.test(labels[0]) && /Global Voices \(CC BY 3\.0\)/.test(labels[1]) &&
         /Mozilla Common Voice \(CC0\)/.test(labels[2]), 'each with its licence: ' + labels.join(' | '));
  assert(labels.every(l => / — [\d.]+ (MB|KB|kB)/.test(l)), 'and its size');
  assert(/Global Storybooks.* on GitHub/.test(labels[0]) && /OPUS.*Global Voices v2018q4/.test(labels[1]) &&
         /Common Voice.* on GitHub/.test(labels[2]), 'and where it comes from: ' + labels.join(' | '));
  eq(await sh.locator('[data-coll-slow]').count(), 0, 'none of these is slow to fetch, and none says so');
  const before = await sh.locator('[data-dl]').innerText();
  const goBefore = await sh.locator('[data-get-go]').innerText();
  await shot(pair, 'a-collections');
  await sh.locator('[data-coll="globalvoices"]').uncheck();
  const after = await sh.locator('[data-dl]').innerText();
  assert(after !== before, `leaving Global Voices out lowers the download said: ${before} -> ${after}`);
  const go = await sh.locator('[data-get-go]').innerText();
  assert(go !== goBefore && go.includes(after), 'and the Get button\'s: ' + go);

  console.log('b) Get: the page says what came from where');
  await sh.locator('[data-get-go]').click();
  await pair.locator('[data-corpus-collections]').waitFor({timeout: 60000});
}
{
  const taken = pair.locator('[data-coll-taken="storybooks"]');
  assert(/African Storybook \(3 translated, CC BY 3\.0\)/.test(await taken.innerText()), 'the stories taken: ' + await taken.innerText());
  const failed = await pair.locator('[data-coll-failed="commonvoice"]').innerText();
  assert(/^Mozilla Common Voice could not be had: .*404/.test(failed), 'Common Voice could not be had, and why: ' + failed);
  eq(await pair.locator('[data-coll-left]').innerText(), 'Left out by you: Global Voices.', 'Global Voices left out by you');
  assert(await pair.locator('[data-get-again-failed]').isVisible(), 'the sentences can be got again');
  eq(await pair.locator('[data-coll-changed]').count(), 0, 'their collections are the ones offered: nothing changed');
  const choice = JSON.parse(await Deno.readTextFile(`${TMP}/corpus/es-en.leave.json`));
  assert(JSON.stringify(choice).includes('globalvoices'), 'the choice is kept beside the sentences');
  const lines = log.join('').split('\n');
  const asked = lines.filter(l => /^fake: /.test(l));
  assert(asked.some(l => /stories\/global-asp\.tar\.gz/.test(l)), 'the stories were fetched from the fake server');
  assert(asked.some(l => /commonvoice\/es\.txt/.test(l)), 'Common Voice was asked of the fake server');
  assert(!lines.some(l => /^(fake|refused): .*(GlobalVoices|globalvoices|pouta)/.test(l)), 'Global Voices was never asked for');
  await shot(pair, 'b-what-came');
}

console.log('c) the practice pack, built from the page by the real builder');
{
  await pair.locator('[data-wd-build]').click();
  await pair.locator('[data-pack-state="current"]').waitFor({timeout: 90000});
  const said = await pair.locator('[data-pack-state="current"]').innerText();
  assert(/African Storybook/.test(said), 'the pack names the collection it drew on: ' + said);
  await pair.close();
}

console.log('d) horno, from a story, with the story credited');
for (const phone of [false, true]) {
  const ctx = phone ? await ctxOf(true) : desk;
  const where = phone ? 'in the app at 390px' : 'on the computer';
  const st = await open(ctx, '/words/es-en/study?topic=cooking', 'study horno ' + where);
  const r = await studied(st);
  eq(r && r.unit, 'horno', where + ': horno is studied');
  assert(/^story:0001:[123]\.0$/.test(r.sentence), where + ': from a page of the story: ' + r.sentence);
  await st.locator('#btn-origin').click();
  const credit = st.locator('[data-credit="storybooks"]');
  await credit.waitFor();
  const text = await credit.innerText();
  for (const bit of ['“El horno”', 'Ana Pérez', 'translated by Cy Ruiz', 'African Storybook', 'CC BY 3.0'])
    assert(text.includes(bit), `${where}: the credit names ${bit}`);
  const links = await credit.locator('[data-credit-link]').evaluateAll(as => as.map(a => a.getAttribute('href')));
  eq(await credit.locator('[data-credit-link]').allInnerTexts(), ['The text', 'Its translation'], where + ': each link says what it opens');
  eq(await credit.evaluate(p => p.scrollWidth <= p.clientWidth), true, where + ': the credit fits its sheet');
  assert(links.length === 2 && /global-asp\/global-asp\/blob\/.*\/es\/0001_el-horno\.md$/.test(links[0]) &&
         /global-asp\/sbc-source\/blob\/.*\/en\/0001_the-oven\.md$/.test(links[1]), where + ': both texts linked: ' + links);
  const sheetText = await st.locator('.wd-sheet, [role="dialog"]').last().innerText();
  assert(!/written by people on Tatoeba/.test(sheetText), where + ': never called Tatoeba\'s');
  // the a0.8.0 UI review (finding 17): the licence is said once -- the credit names it, no line repeats it
  eq((sheetText.match(/CC BY 3\.0/g) || []).length, 1, where + ': the licence is said once: ' + sheetText.replace(/\s+/g, ' '));
  // and the story's choices give nothing away by their look: no option ends in a full stop, none is the odd capital
  const opts = (await st.locator('#study-stage .ex-option, #study-stage .ex-bank .ex-item').allInnerTexts()).map(t => t.trim());
  assert(!opts.some(o => /[.!?;:]$/.test(o)) && opts.filter(o => /^\p{Lu}\p{Ll}/u.test(o)).length !== 1,
         where + ': the choices look alike: ' + opts.join(' | '));
  if (phone) eq(await sideways(st), 0, where + ': nothing sideways');
  await shot(st, phone ? 'd-origin-phone' : 'd-origin-desk');
  await st.close();
  if (phone) await ctx.close();
}

console.log('e) getting them again remembers the choice');
{
  pair = await pairPage(desk);
  await pair.locator('[data-get-again-failed]').click();
  const sh = sheetOf(pair);
  await sh.locator('[data-collections]').waitFor();
  const boxes = await sh.locator('[data-coll]').evaluateAll(bs => bs.map(b => [b.dataset.coll, b.checked]));
  eq(boxes, [['storybooks', true], ['globalvoices', false], ['commonvoice', true]], 'Global Voices still left out');
  await sh.locator('button', {hasText: 'Cancel'}).click();
  await pair.close();
}

console.log('e2) CoVoST says beside its tick that it is slow to fetch');
{
  const fa = await open(desk, '/words/fa-en/', 'pair fa-en');
  await fa.waitForSelector('[data-status]');
  await fa.locator('[data-get-corpus]').click();
  const sh = sheetOf(fa);
  await sh.locator('[data-collections]').waitFor();
  const cov = sh.locator('.wd-coll', {has: fa.locator('[data-coll="covost"]')});
  eq(await cov.locator('[data-coll="covost"]').isDisabled(), false, 'CoVoST can be ticked here');
  eq(await cov.locator('[data-coll="covost"]').isChecked(), true, 'and is ticked at first (decided with the owner)');
  eq(await sh.locator('[data-coll="globalvoices"]').isChecked(), true, 'as Global Voices is');
  const slow = await cov.locator('[data-coll-slow]').innerText();
  assert(/Slow to fetch/.test(slow) && /several minutes/.test(slow), 'and says it is slow, and why: ' + slow);
  eq(await sh.locator('[data-coll-slow]').count(), 1, 'it alone');
  await shot(fa, 'e2-covost-slow');
  // MIZAN (a0.8.4): Persian with English only, after Global Voices, ticked, its licence, its measured size (one
  // package of 59 MB) and the sentences it keeps, from OPUS; left out, the download said falls by its size
  const keys = await sh.locator('[data-coll]').evaluateAll(bs => bs.map(b => b.dataset.coll));
  eq(keys.indexOf('mizan'), keys.indexOf('globalvoices') + 1, 'Mizan is drawn from after Global Voices: ' + keys);
  const miz = sh.locator('.wd-coll', {has: fa.locator('[data-coll="mizan"]')});
  eq(await miz.locator('[data-coll="mizan"]').isChecked(), true, 'Mizan is ticked at first, as every collection is');
  const mt = (await miz.innerText()).replace(/\s+/g, ' ');
  assert(/Mizan \(CC BY 4\.0\) — 59(\.\d)? MB, about [\d ]+ translated sentences · OPUS's Mizan v1/.test(mt),
         'with its licence, its size, what it keeps and where it comes from: ' + mt);
  const dlBefore = await sh.locator('[data-dl]').innerText();
  await miz.locator('[data-coll="mizan"]').uncheck();
  const dlAfter = await sh.locator('[data-dl]').innerText();
  assert(dlAfter !== dlBefore, `leaving Mizan out lowers the download said: ${dlBefore} -> ${dlAfter}`);
  await shot(fa, 'e2-mizan-left-out');
  await sh.locator('button', {hasText: 'Cancel'}).click();
  await fa.close();
  // and Settings, Reading help: the Persian-English sentences' size line names Mizan with its licence
  const help = await open(desk, '/settings/reading-help/', 'reading help, Persian');
  const frow = help.locator('[data-row="corpus:fa-en"]');
  for (const t = Date.now(); !(await frow.count());) {
    const opener = help.locator('[data-open="fa"]');
    if (await opener.count()) await opener.click();
    if (Date.now() - t > 15000) throw Error('FAIL: no row for the Persian-English sentences');
    await sleep(200);
  }
  const ftext = (await frow.innerText()).replace(/\s+/g, ' ');
  assert(/of the download from .*Global Voices \(CC BY 3\.0\), Mizan \(CC BY 4\.0\), .*for the Words door/.test(ftext),
         'Settings names Mizan and its licence among the collections sized apart: ' + ftext);
  await help.close();
  // a computer without the Parquet library: CoVoST is listed, unticked and greyed, with its reason; the rest as
  // they were (the improvements' 6.1: "CoVoST is left out, the pair's page says why, and nothing else changes").
  // Arabic's pair, whose plan the server has not yet remembered (serve.py reading_plan keeps one PLAN_FOR seconds)
  await Deno.writeTextFile(`${TMP}/no-pyarrow`, '');
  try {
    const fa2 = await open(desk, '/words/ar-en/', 'pair ar-en, no library');
    await fa2.waitForSelector('[data-status]');
    await fa2.locator('[data-get-corpus]').click();
    const sh2 = sheetOf(fa2);
    await sh2.locator('[data-collections]').waitFor();
    const box = sh2.locator('[data-coll="covost"]');
    eq([await box.isChecked(), await box.isDisabled()], [false, true], 'without the library CoVoST is unticked and greyed');
    const why = await sh2.locator('.wd-coll', {has: fa2.locator('[data-coll="covost"]')}).locator('[data-coll-why]').innerText();
    assert(/CoVoST 2 is left out/.test(why) && /Parquet library \(pyarrow\)/.test(why), 'and says why: ' + why);
    eq(await sh2.locator('[data-coll]:not([data-coll="covost"])').evaluateAll(bs => bs.every(b => b.checked && !b.disabled)),
       true, 'every other collection as it was: ticked');
    await sh2.locator('button', {hasText: 'Cancel'}).click();
    await fa2.close();
  } finally {
    await Deno.remove(`${TMP}/no-pyarrow`).catch(() => {});
  }
}

console.log('e3) sentences fetched with a collection Words dropped: offered again, never named');
{
  // as a corpus fetched before the change holds it: a row of its own, its row in `coll`, and its state in meta
  const DROP = `import json, sqlite3, sys
c = sqlite3.connect(sys.argv[1])
c.execute("INSERT INTO xpair (id, src, dst, coll, grp, ref, credit, piv) VALUES (9001, ?, ?, 'phrasebook', 1, "
          "'phrasebook:es:1:1.1', '', 0)", ("El horno está caliente, la cena está lista.", "The oven is hot, dinner is ready."))
c.execute("INSERT INTO coll (key, grp, name, licence, kind) VALUES ('phrasebook', 1, 'Wikivoyage', 'CC BY-SA 4.0', 'pairs')")
st = json.loads(c.execute("SELECT value FROM meta WHERE key = 'outside'").fetchone()[0])
st["phrasebook"] = {"name": "Wikivoyage", "state": "taken", "sentences": 1}
c.execute("UPDATE meta SET value = ? WHERE key = 'outside'", (json.dumps(st),))
c.commit()`;
  const dropped = await run(PY, ['-c', DROP, `${TMP}/corpus/es-en.db`]);
  eq(dropped.code, 0, 'the corpus holds a collection Words dropped' + dropped.err);
  const NAMED = /phrase\s*book|wikivoyage/i;
  for (const phone of [false, true]) {
    const ctx = phone ? await ctxOf(true) : desk;
    const where = phone ? 'in the app at 390px' : 'on the computer';
    pair = await pairPage(ctx);
    const said = await pair.locator('[data-coll-changed]').innerText();
    assert(/no longer uses/.test(said) && /Get the sentences again/.test(said), where + ': the page says its collections changed: ' + said);
    assert(await pair.locator('[data-get-again-failed]').isVisible(), where + ': and offers to get the sentences again');
    eq(await pair.locator('[data-coll-taken]').evaluateAll(xs => xs.map(x => x.dataset.collTaken)), ['storybooks'],
       where + ': what the sentences came from, the dropped collection not among it');
    const page = await pair.locator('body').innerText();
    assert(!NAMED.test(page), where + ': the page names it nowhere');
    if (phone) eq(await sideways(pair), 0, where + ': nothing sideways');
    await shot(pair, phone ? 'e3-changed-phone' : 'e3-changed-desk');
    await pair.locator('[data-get-again-failed]').click();
    const sh = sheetOf(pair);
    await sh.locator('[data-collections]').waitFor();
    eq(await sh.locator('[data-coll]').evaluateAll(bs => bs.map(b => b.dataset.coll)), ['storybooks', 'globalvoices', 'commonvoice'],
       where + ': the sheet offers the collections there are, and only them');
    assert(!NAMED.test(await sh.innerText()), where + ': the sheet names it nowhere');
    await sh.locator('button', {hasText: 'Cancel'}).click();
    await pair.close();
    if (phone) await ctx.close();
  }
}

console.log('e4) a file that is not the one written for: not used, and said');
{
  const SIZE = `import sys; sys.path.insert(0, "lib"); from outside import commonvoice; print(commonvoice.FILES["es"][1])`;
  const n = Number((await run(PY, ['-c', SIZE])).out.trim());
  assert(n > 0, 'Common Voice\'s Spanish file has its size written: ' + n);
  const line = 'Una frase que nadie escribe asi.\n';                 // ASCII: one byte a character
  await Deno.mkdir(`${TMP}/fake/commonvoice`, {recursive: true});
  await Deno.writeTextFile(`${TMP}/fake/commonvoice/es.txt`, line.repeat(Math.ceil(n / line.length)).slice(0, n));
  eq((await Deno.stat(`${TMP}/fake/commonvoice/es.txt`)).size, n, 'served: a file of its very size, with other bytes');
  const asked = () => log.join('').split('\n').filter(l => /^fake: .*commonvoice\/es\.txt.* 200 /.test(l)).length;
  pair = await pairPage(desk);
  await pair.locator('[data-get-again-failed]').click();
  const sh = sheetOf(pair);
  await sh.locator('[data-collections]').waitFor();
  await sh.locator('[data-get-go]').click();
  const failed = await until(async () => {
    const f = pair.locator('[data-coll-failed="commonvoice"]');
    const t = (await f.count()) ? await f.innerText() : '';
    return /not the file this Parseh was written for, so it was not used/.test(t) && t;
  }, 90000, 'the page to say Common Voice\'s file was not used');
  assert(/^Mozilla Common Voice could not be had: /.test(failed), 'the page names it and says why: ' + failed);
  eq(asked(), 1, 'the file was fetched (and answered) once');
  eq(await pair.locator('[data-coll-taken]').evaluateAll(xs => xs.map(x => x.dataset.collTaken)), ['storybooks'],
     'none of its sentences was taken; the stories were');
  assert(await pair.locator('[data-get-again-failed]').isVisible(), 'and the sentences can be got again');
  await shot(pair, 'e4-not-the-file');
  await pair.close();
}

console.log('f) nothing went wrong');
eq(errors, [], 'no page error');
eq(log.join('').match(/Traceback[^]*/)?.[0] || '', '', 'no traceback from the server');
eq(log.join('').split('\n').filter(l => /^refused: /.test(l)), [], 'nothing was asked of any address but the fake server');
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
