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
// the same page in the dark theme, then back (a UI picture is read light AND dark)
async function darkShot(page, name) {
  if (!SHOTS) return;
  const was = await page.evaluate(() => document.documentElement.getAttribute('data-theme'));
  await page.emulateMedia({colorScheme: 'dark'});
  await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'));
  await shot(page, name + '-dark');
  await page.evaluate(w => w == null ? document.documentElement.removeAttribute('data-theme')
                                     : document.documentElement.setAttribute('data-theme', w), was);
  await page.emulateMedia({colorScheme: 'light'});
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
// THE PAIR PAGE (a0.8.5, the new-collections brief A, B): the collections note names a collection new or older, with
// Get the sentences again…, whose sheet has it ticked and marked; on the computer and in the app's look at 390 px
const oneLine = t => t.replace(/\s+/g, ' ').trim();
async function pairNote(ctx, phone, what, key, line, mark, shotName) {
  const where = phone ? 'pair page at 390px (app)' : 'pair page on the computer';
  const pg = await pairPage(ctx);
  const note = pg.locator(`[data-corpus-collections] [data-coll-${what}]`);
  assert(await note.count() === 1, `${where}: the note has its ${what} line`);
  const said = oneLine(await note.innerText());
  assert(line.test(said), `${where}: ${said}`);
  eq(await pg.locator('[data-corpus-collections] [data-get-again-failed]').count(), 1, where + ': with Get the sentences again…');
  if (phone) eq(await sideways(pg), 0, where + ': nothing sideways');
  // a word too long to break widens the layout itself on a phone, which `sideways` cannot see: the page stays 390 px
  if (phone) eq(await pg.evaluate(() => innerWidth), 390, where + ': the page stays as wide as the screen');
  await shot(pg, shotName); await darkShot(pg, shotName);
  await pg.locator('[data-get-again-failed]').click();
  const sh = sheetOf(pg);
  await sh.locator('[data-collections]').waitFor();
  eq(await sh.locator(`[data-coll="${key}"]`).isChecked(), true, where + `: ${key} ticked in the sheet`);
  assert(mark.test(await sh.locator(`[data-coll-mark="${what}"]`).innerText()), where + `: and marked ${what}`);
  await sh.locator('button', {hasText: 'Cancel'}).click();
  await pg.close();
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

// ---- a0.8.5, the new-collections brief: Settings -> Reading help, on the computer (1280px) and at 390px ----
async function helpRow(ctx, code, key, label) {
  const help = await open(ctx, '/settings/reading-help/', label);
  const row = help.locator(`[data-row="${key}"]`);
  for (const t = Date.now(); !(await row.count());) {
    const opener = help.locator(`[data-open="${code}"]`);
    if (await opener.count()) await opener.click();
    if (Date.now() - t > 15000) throw Error('FAIL: no row ' + key);
    await sleep(200);
  }
  return [help, row];
}
const flat = t => t.replace(/\s+/g, ' ');
const corpusJob = async key => (await (await fetch(B + '/lookup/api/status', {method: 'POST', body: '{}',
  headers: {'Content-Type': 'application/json'}})).json()).jobs?.corpus?.[key];
// a job started at or after `t0` (seconds) and ended
async function gotAgain(key, t0) {
  await until(async () => { const j = await corpusJob(key); return j && (j.started || 0) >= t0 - 1 && !j.running && !j.waiting; },
              120000, 'the sentences ' + key + ' to be got again');
}

console.log('s1) his exact case on the pages: Persian-English sentences with his six collections, no Mizan');
{
  const HIS = `import json, sqlite3, sys
sys.path.insert(0, "lib")
import corpus
path = sys.argv[1]
c = corpus.create(path)
six = {"UD_Persian-PerDT": ("UD_Persian-PerDT", 20766, "solo"), "UD_Persian-Seraji": ("UD_Persian-Seraji", 2599, "solo"),
       "commonvoice": ("Mozilla Common Voice", 19161, "solo"), "covost": ("CoVoST 2", 246151, "pairs"),
       "globalvoices": ("Global Voices", 1644, "pairs"), "storybooks": ("African Storybook", 692, "pairs")}
st = {k: {"name": n, "state": "taken", "sentences": s, "seconds": 1.0} for k, (n, s, _k) in six.items()}
for k, (n, s, kind) in six.items():
    c.execute("INSERT INTO coll (key, grp, name, licence, kind, sentences) VALUES (?,?,?,?,?,?)", (k, 1, n, "", kind, s))
c.executemany("INSERT OR REPLACE INTO meta (key, value) VALUES (?,?)", [("outside", json.dumps(st)), ("pairs", "23000"),
              ("built", "2026-12-07"), ("lang", "fa"), ("gloss", "en"), ("source", "Tatoeba (tatoeba.org)"), ("licence", "CC BY 2.0 FR")])
c.commit()`;
  const made = await run(PY, ['-c', HIS, `${TMP}/corpus/fa-en.db`]);
  eq(made.code, 0, 'his sentences are here' + made.err);
  for (const phone of [false, true]) {
    const ctx = phone ? await ctxOf(true) : desk;
    const where = phone ? 'at 390px' : 'on the computer';
    const [help, row] = await helpRow(ctx, 'fa', 'corpus:fa-en', 'reading help, his case ' + where);
    const text = flat(await row.innerText());
    eq(flat(await row.locator('[data-coll-new]').innerText()), 'Mizan is new since these were built: Rebuild adds it.',
       where + ': the row says Mizan is new');
    eq(await row.locator('button[data-get]').getAttribute('class'), 'go', where + ': and its Rebuild is the primary button');
    const credits = await row.locator('[data-credits] [data-credit]').evaluateAll(xs => xs.map(x => x.dataset.credit));
    eq(credits, ['tatoeba', 'covost', 'storybooks', 'globalvoices', 'commonvoice', 'UD_Persian-PerDT', 'UD_Persian-Seraji'],
       where + ': Tatoeba and his six are credited, Tatoeba first');
    for (const bit of ['Tatoeba (tatoeba.org) · CC BY 2.0 FR', 'CoVoST 2 · CC0', 'African Storybook · CC BY 3.0', 'Global Voices · CC BY 3.0',
                       'Mozilla Common Voice · CC0', 'UD_Persian-PerDT · CC BY-SA 4.0'])
      assert(text.includes(bit), `${where}: the credit names ${bit}`);
    assert(!/Mizan ·/.test(flat(await row.locator('[data-credits]').innerText())), where + ': Mizan is not credited: it is not held');
    assert(/271 487 sentence pairs: Tatoeba 23 000, CoVoST 2 246 151, African Storybook 692, Global Voices 1 644/.test(text.replace(/,(?=\d)/g, ' ')) ||
           /271,487 sentence pairs: Tatoeba 23,000, CoVoST 2 246,151, African Storybook 692, Global Voices 1,644/.test(text),
           where + ': the facts say the total and its parts: ' + text);
    if (phone) eq(await sideways(help), 0, where + ': nothing sideways');
    await shot(help, phone ? 's1-his-case-phone' : 's1-his-case-desk'); await darkShot(help, phone ? 's1-his-case-phone' : 's1-his-case-desk');
    // Rebuild opens the choice, Mizan ticked and marked new
    await row.locator('button[data-get]').click();
    await row.locator('[data-rh-collections]').waitFor();
    const miz = row.locator('label.rh-coll', {has: help.locator('[data-rh-coll="mizan"]')});
    eq(await miz.locator('input').isChecked(), true, where + ': Mizan is ticked in the choice');
    assert(/new since these sentences were fetched/.test(await miz.innerText()), where + ': and marked new: ' + await miz.innerText());
    assert(/Tatoeba’s own sentences are always taken/.test(await row.innerText()), where + ': Tatoeba is always taken, said');
    if (phone) eq(await sideways(help), 0, where + ': the choice, nothing sideways');
    await shot(help, phone ? 's1-choice-phone' : 's1-choice-desk'); await darkShot(help, phone ? 's1-choice-phone' : 's1-choice-desk');
    await row.locator('button[data-cancel]').click();
    await help.close();
    if (phone) await ctx.close();
  }
  await Deno.remove(`${TMP}/corpus/fa-en.db`);
}

console.log('s2) the licences page holds every source the rows credit');
{
  const lic = await open(desk, '/licences/', 'licences');
  const t = flat(await lic.locator('#outside').innerText());
  for (const bit of ['CoVoST 2', 'African Storybook', 'Global Voices', 'Mizan', 'Mozilla Common Voice', 'UD_Persian-PerDT', 'Kashefi'])
    assert(t.includes(bit), 'the licences page names ' + bit);
  await lic.close();
}

console.log('e6s) a collection fetched by an older Parseh: Settings says so, Rebuild gets it again');
{
  const OLD = `import json, sqlite3, sys
c = sqlite3.connect(sys.argv[1])
st = json.loads(c.execute("SELECT value FROM meta WHERE key = 'outside'").fetchone()[0])
st["storybooks"]["rules"] = 0
c.execute("UPDATE meta SET value = ? WHERE key = 'outside'", (json.dumps(st),))
c.commit()`;
  eq((await run(PY, ['-c', OLD, `${TMP}/corpus/es-en.db`])).code, 0, 'the stories recorded with fetch rules 0');
  for (const phone of [true, false]) {
    const ctx = phone ? await ctxOf(true) : desk;
    const where = phone ? 'at 390px' : 'on the computer';
    await pairNote(ctx, phone, 'older', 'storybooks',
      /^African Storybook was fetched by an older Parseh, which got it differently\. Get the sentences again to have it as this one does\.$/,
      /fetched by an older Parseh/, phone ? 'e6-pair-phone' : 'e6-pair-desk');
    const [help, row] = await helpRow(ctx, 'es', 'corpus:es-en', 'reading help, older ' + where);
    eq(flat(await row.locator('[data-coll-older]').innerText()),
       'African Storybook was fetched by an older Parseh, which got it differently: Rebuild to have it as this one does.',
       where + ': the row says the stories were fetched by an older Parseh');
    eq(await row.locator('button[data-get]').getAttribute('class'), 'go', where + ': Rebuild is the primary button');
    if (phone) eq(await sideways(help), 0, where + ': nothing sideways');
    await shot(help, phone ? 'e6-older-phone' : 'e6-older-desk');
    if (phone) { await help.close(); await ctx.close(); continue; }
    const storiesBefore = log.join('').split('\n').filter(l => /^fake: .*stories\/global-asp\.tar\.gz/.test(l)).length;
    await row.locator('button[data-get]').click();
    await row.locator('[data-rh-collections]').waitFor();
    eq(await row.locator('[data-rh-coll]').evaluateAll(bs => bs.map(b => [b.dataset.rhColl, b.checked])),
       [['storybooks', true], ['globalvoices', false], ['commonvoice', true]], where + ': the kept choice: Global Voices left out on the pair page');
    assert(/fetched by an older Parseh/.test(await row.locator('[data-rh-mark="storybooks"]').innerText()), where + ': the stories marked older');
    const t0 = Date.now() / 1000;
    const posted = help.waitForRequest(r => r.url().endsWith('/lookup/api/getcorpus'));
    await row.locator('button[data-yes]').click();
    eq((await posted).postDataJSON().leave, ['globalvoices'], where + ': the leave posted is the one kept');
    await gotAgain('es-en', t0);
    await help.close();
    const [h2, r2] = await helpRow(desk, 'es', 'corpus:es-en', 'reading help, older, got again');
    eq(await r2.locator('[data-coll-older]').count(), 0, where + ': got again, the line is gone');
    const storiesAfter = log.join('').split('\n').filter(l => /^fake: .*stories\/global-asp\.tar\.gz/.test(l)).length;
    eq(storiesAfter, storiesBefore + 1, 'the stories were fetched again');
    await h2.close();
  }
}

console.log('e5s) a collection offered after the sentences were fetched: Settings names it; the choice follows the pair page');
{
  const NEW = `import json, sqlite3, sys
c = sqlite3.connect(sys.argv[1])
st = json.loads(c.execute("SELECT value FROM meta WHERE key = 'outside'").fetchone()[0])
st.pop("commonvoice", None)
c.execute("UPDATE meta SET value = ? WHERE key = 'outside'", (json.dumps(st),))
c.execute("DELETE FROM coll WHERE key = 'commonvoice'")
c.commit()`;
  eq((await run(PY, ['-c', NEW, `${TMP}/corpus/es-en.db`])).code, 0, 'Common Voice taken out of the recorded state and of coll');
  for (const phone of [true, false]) {
    const ctx = phone ? await ctxOf(true) : desk;
    const where = phone ? 'at 390px' : 'on the computer';
    await pairNote(ctx, phone, 'new', 'commonvoice',
      /^New since these sentences were fetched: Mozilla Common Voice \(.+\)\. Get the sentences again to add it\.$/,
      /new since these sentences were fetched/, phone ? 'e5-pair-phone' : 'e5-pair-desk');
    const [help, row] = await helpRow(ctx, 'es', 'corpus:es-en', 'reading help, new ' + where);
    eq(flat(await row.locator('[data-coll-new]').innerText()), 'Mozilla Common Voice is new since these were built: Rebuild adds it.',
       where + ': the row names Common Voice as new');
    if (phone) eq(await sideways(help), 0, where + ': nothing sideways');
    await shot(help, phone ? 'e5-new-phone' : 'e5-new-desk'); await darkShot(help, phone ? 'e5-new-phone' : 'e5-new-desk');
    if (phone) { await help.close(); await ctx.close(); continue; }
    // the size is measured (the harness's MEASURED): Rebuild opens the choice all the same
    await row.locator('button[data-get]').click();
    await row.locator('[data-rh-collections]').waitFor();
    assert(/new since these sentences were fetched/.test(await row.locator('[data-rh-mark="commonvoice"]').innerText()),
           where + ': Common Voice ticked and marked new');
    eq(await row.locator('[data-rh-coll="commonvoice"]').isChecked(), true, where + ': ticked');
    const dlBefore = await row.locator('[data-rh-dl]').innerText();
    await row.locator('[data-rh-coll="storybooks"]').uncheck();
    const dlAfter = await row.locator('[data-rh-dl]').innerText();
    assert(dlAfter !== dlBefore, `${where}: leaving the stories out lowers the download said: ${dlBefore} -> ${dlAfter}`);
    assert((await row.locator('button[data-yes]').innerText()).includes(dlAfter), where + ': and the button says it');
    const storiesBefore = log.join('').split('\n').filter(l => /^fake: .*stories\//.test(l)).length;
    const t0 = Date.now() / 1000;
    const posted = help.waitForRequest(r => r.url().endsWith('/lookup/api/getcorpus'));
    await row.locator('button[data-yes]').click();
    eq([...(await posted).postDataJSON().leave].sort(), ['globalvoices', 'storybooks'], where + ': the leave posted follows the ticks');
    await gotAgain('es-en', t0);
    const kept = JSON.parse(await Deno.readTextFile(`${TMP}/corpus/es-en.leave.json`)).leave;
    eq(kept, ['globalvoices', 'storybooks'], 'and is the one kept beside the sentences');
    eq(log.join('').split('\n').filter(l => /^fake: .*stories\//.test(l)).length, storiesBefore, 'the fetch asked for nothing unticked');
    await help.close();
    const [h2, r2] = await helpRow(desk, 'es', 'corpus:es-en', 'reading help, new, got again');
    eq(await r2.locator('[data-coll-new]').count(), 0, where + ': got again, the line is gone (whatever came of Common Voice)');
    await h2.close();
    // the choice made in Settings is the pair page's: its sheet shows the stories left out
    pair = await pairPage(desk);
    await pair.locator('[data-get-again-failed]').click();
    const sh = sheetOf(pair);
    await sh.locator('[data-collections]').waitFor();
    eq(await sh.locator('[data-coll]').evaluateAll(bs => bs.map(b => [b.dataset.coll, b.checked])),
       [['storybooks', false], ['globalvoices', false], ['commonvoice', true]], 'the pair page\'s sheet shows the choice made in Settings');
    await sh.locator('button', {hasText: 'Cancel'}).click();
    await pair.close();
  }
}

console.log('c-s) a dictionary built by older rules: its note and a primary Rebuild');
{
  const RULES = `import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('rules', '0')")
c.commit()`;
  eq((await run(PY, ['-c', RULES, `${TMP}/dict/es.db`])).code, 0, 'the Spanish dictionary recorded with rules 0');
  for (const phone of [false, true]) {
    const ctx = phone ? await ctxOf(true) : desk;
    const where = phone ? 'at 390px' : 'on the computer';
    const [help, row] = await helpRow(ctx, 'es', 'dict:es', 'reading help, dictionary rules ' + where);
    eq(flat(await row.locator('[data-dict-rules]').innerText()),
       'Built by an older Parseh, which read Wiktionary differently: Rebuild to have this version’s dictionary. The download is taken again; the old one stays until the new one is whole.',
       where + ': the dictionary says it was built by older rules');
    eq(await row.locator('[data-dict-index]').count(), 0, where + ': not the index note');
    eq(await row.locator('button[data-get]').getAttribute('class'), 'go', where + ': Rebuild is the primary button');
    assert(/Built by an older Parseh/.test(await row.locator('.st').innerText()), where + ': its state says so');
    await shot(help, phone ? 'c-dict-rules-phone' : 'c-dict-rules-desk'); await darkShot(help, phone ? 'c-dict-rules-phone' : 'c-dict-rules-desk');
    await help.close();
    if (phone) await ctx.close();
  }
  const BACK = `import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
c.execute("DELETE FROM meta WHERE key = 'rules'")
c.commit()`;
  await run(PY, ['-c', BACK, `${TMP}/dict/es.db`]);
}

console.log('d1) a pack built again names pictures that are not here: the pair page offers the missing ones');
{
  // the pack names five pictograms, three of whose pictures were got ("Pictures for Words only"): the two others
  // came with the pack built again (the new-collections brief D1)
  const PICT = `import json, os, sqlite3, sys
c = sqlite3.connect(sys.argv[1])
has = json.loads((c.execute("SELECT value FROM meta WHERE key = 'has'").fetchone() or ["{}"])[0] or "{}")
has["pictograms"] = "en"
c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('has', ?)", (json.dumps(has),))
c.executemany("INSERT INTO pict (key, pid, names) VALUES (?, ?, 1)", [("w%d" % i, i) for i in (101, 102, 103, 104, 105)])
c.commit()
d = os.path.join(sys.argv[2], "pictograms")
os.makedirs(d, exist_ok=True)
for i in (101, 102, 103):
    open(os.path.join(d, "%d.png" % i), "wb").write(b"png")
# what the packs here name in all (the harness's other packs name pictograms too) and what is not here
ids = set()
top = os.path.dirname(sys.argv[1])
for n in os.listdir(top):
    if n.endswith(".words.db") and not n.startswith("."):
        ids |= {p for (p,) in sqlite3.connect(os.path.join(top, n)).execute("SELECT DISTINCT pid FROM pict") if isinstance(p, int) and p > 0}
have = {int(n[:-4]) for n in os.listdir(d) if n.endswith(".png") and n[:-4].isdigit()}
print(json.dumps({"ids": len(ids), "missing": len(ids - have)}))`;
  const made = await run(PY, ['-c', PICT, `${TMP}/corpus/es-en.words.db`, `${TMP}/arasaac`]);
  eq(made.code, 0, 'the pack names five more pictograms, three of their pictures here');
  const want = JSON.parse(made.out.trim().split('\n').pop());
  assert(want.missing >= 2 && want.missing < want.ids, 'some pictures here, some missing: ' + JSON.stringify(want));
  for (const phone of [false, true]) {
    const ctx = phone ? await ctxOf(true) : desk;
    const where = phone ? 'pair page at 390px (app)' : 'pair page on the computer';
    const pg = await pairPage(ctx);
    const line = pg.locator('[data-some-pictures]');
    eq(await line.count(), 1, where + ': the missing pictures are said');
    eq(oneLine(await line.innerText()), `${want.missing} words of the practice packs here have no picture on ${phone ? 'this device' : 'this computer'} yet: ` +
       'the packs were built again since the pictures were fetched.', where + ': in words');
    assert(/^Get the missing pictures · .+…$/.test(oneLine(await pg.locator('[data-wd-pictures]').innerText())), where + ': with its button and size');
    if (phone) eq(await sideways(pg), 0, where + ': nothing sideways');
    if (phone) eq(await pg.evaluate(() => innerWidth), 390, where + ': the page stays as wide as the screen');
    await shot(pg, phone ? 'd1-pictures-phone' : 'd1-pictures-desk'); await darkShot(pg, phone ? 'd1-pictures-phone' : 'd1-pictures-desk');
    await pg.locator('[data-wd-pictures]').click();
    const sh = sheetOf(pg);
    assert(new RegExp(`${want.missing} of the ${want.ids} ARASAAC pictograms the practice packs here name, not here yet`).test(oneLine(await sh.innerText())), where + ': the sheet counts the missing ones');
    await sh.locator('button', {hasText: 'Cancel'}).click();
    await pg.close();
    if (phone) await ctx.close();
  }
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
