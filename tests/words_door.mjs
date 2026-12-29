// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { assert, eq, has, until, still, failed, skipped, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_door.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// THE WORDS DOOR'S PAGES (a0.8.0, lib/wordspage.py, lib/words.js), DRIVEN on the REAL hub (tests/words_harness.py:
// serve.main over a temporary tree with an Italian-English and a Persian-English practice pack), with a mouse at
// 1280x800 and a finger at 390x844, in the order a person meets them:
//
//  a) THE HUB: six main doors, three to a row on the computer (two, then one, as it narrows); one column on a phone,
//     two from 600px; the Words door with its due count, a tag of kind "due"
//  b) THE DOOR AND A PAIR: the door sends the hub's chosen language to its pair; the pair says its pack, its levels
//     (one row a band, with words, new, learning and known) and what topics it has; German has no sentences and
//     "Get them" says the size and the room before anything starts; Japanese has sentences and no pack, and
//     "Build the practice pack" runs as a task whose progress is drawn until the levels come
//  c) SETTINGS AND + ADD A WORD: a setting changed on the page is the store's; a word typed, its meaning tapped as a
//     chip, added; typed again the door says it is added already and first in the next session; the typed field turns the
//     keyboard's corrections off; "Added by me" is a topic
//  d) STUDYING: the added word first (a flip card: Show answer, the four ratings with their intervals); then new
//     words -- a bank cloze answered through the blank's cloud, a meaning choice -- each verdict the server's;
//     a wrong answer is said with the answer and "I was right" counts it as right in one tap
//  e) THE ⓘ SHEET: Tatoeba's numbers as links to tatoeba.org, the licence, the word's page; Copy into a deck… lands the
//     exercise in a deck of the Exercises door named for Words in Italian; Bad sentence takes the pair off for good
//  f) A WORD'S PAGE: its senses, its sentences with their origin (a pivot's middle sentence), Copy into a deck…
//  g) A PHONE: the pair and the study page at 390px, nothing sideways, the sheet from the foot of the screen
//  h) THE HUB'S COUNT is the door's: the Words door says what the pair's page says is due
//  j) THE REVIEW'S POINTS: a Persian sentence's transliteration and a Japanese one's kana under it, a gap at the blank,
//     Hide transliterations; a second human translation accepted on the full sentence; Let me choose this word, not type it
//     (the word's page, the ⓘ sheet on a phone); an added word first, before a review due, its typed meaning named
//     as the learner's; build the sentence in Japanese, cut into its pieces
//  l) THE REVIEW'S POINTS OF LANE L: the exercise's own Hint makes a right answer Hard; a word chosen, not typed,
//     before it was studied can be added; "already" after a plain Add offers to bring the review forward, and does;
//     "level 2" holds for the reviews and the counts; the full sentence stays in view above the keyboard (app, 390px)
//  k) THE DICTIONARY (7.4 of the improvements brief), against kaikki's stand-in (a local server): an Italian dictionary
//     without examples is fetched again from "Fetch the dictionary again · size", the job followed until the card
//     changes and the pack is behind; a thin pair's "Build the practice pack · size" gets Catalan's dictionary first;
//     Turkish's request is never answered, and that pack is built without it and says why
//  m) THE UI REVIEW'S STUDY PAGE (lane U1): what each exercise asks over it, the asked word in colour, the field in the
//     language it expects (a Persian word's meaning typed left to right), the Persian blank in its sentence with no
//     slot letter, the phone's bar (ⓘ and + Add a word, "I was right" a row, Next where Check was, the top row folded
//     with the keyboard up), no toast or Working pill on a button, the ⓘ sheet's three buttons and plain credits
//  o) YOUR OWN BOOKS FIRST, SAID (a0.8.5, the books-first brief D): "The sentences the door may use" offers no 3 (it
//     allows what 2 allows; a stored 3 shows as 2) and says under it that your books are used at every setting; the
//     levels say how new words come, the books' card how sentences come; a pack whose shelf moved is behind, names
//     the video, and offers Build it again; a word's page lists its own chunk first
//  i) NOTHING WENT WRONG: no page error, no traceback, the checkout's config/ as it was
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-words-'});
const td = new TextDecoder();
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36';

const configBefore = (await run(PY, ['-c', OWN])).out;
const built = await run(PY, ['tests/words_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
// the hub over the tree this suite built (TMP): the launcher binds its port and keeps its log
const srv = await startServer({harness: 'tests/words_harness.py', args: ['serve', TMP, '{port}'], ready: '/__activity', ms: 90000});
const B = srv.base;
const KNOWN = [/\/mt\/(en-en|engine)\/meta\.json/, /Failed to load resource: the server responded with a status of 404/];
const errors = [];
function watch(page, label) {
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
  // and which request it was, for an answer of 400 or more that is not a 404 (the console line names none)
  page.on('response', r => { if (r.status() >= 400 && r.status() !== 404) errors.push(`${label}: ${r.status()} ${r.request().method()} ${r.url()}`); });
}
// the answers a part lost on purpose: the browser says each in its console, this many times on this page and no more
function lostOnPurpose(label, n) {
  const said = `${label}: console: Failed to load resource: net::ERR_CONNECTION_RESET`;
  eq(errors.filter(e => e === said).length, n, label + ': the browser names what was lost on purpose, and only that');
  for (let i = errors.length - 1; i >= 0; i--) if (errors[i] === said) errors.splice(i, 1);
}
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: true});
}
async function api(path, body) {
  const r = await fetch(B + path, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {});
  return {status: r.status, json: await r.json().catch(() => null)};
}
const bin = Deno.env.get('CHROME_BIN');
let browser, failure;
async function ctxOf(kind, lang) {
  const phone = kind === 'phone';
  const opts = phone ? {viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: ANDROID}
    : typeof kind === 'object' ? kind : {viewport: {width: 1280, height: 800}};
  const mobile = phone || !!opts.mobileMode;
  delete opts.mobileMode;
  const ctx = await browser.newContext(opts);
  await ctx.addCookies([{name: 'parseh_mode', value: mobile ? 'mobile' : 'browser', url: B}]);
  await ctx.addInitScript(([m, l]) => {
    try { localStorage.setItem('parseh_mode', m); if (l) localStorage.setItem('parseh_lang', l); } catch (e) {}
  }, [mobile ? 'mobile' : 'browser', lang || '']);
  return ctx;
}
// THE TWO NAMES OF A LANGUAGE APART on the door's list (the UI review's finding 2): the gap between the language's
// own name and its English one, measured as drawn, per row -> the rows whose names touch
// (a0.8.5's look-and-use review: and each "N due" tag apart from the name before it; a row whose English name is its
// own name -- English -- says it once, so there is no second name to measure)
const touching = pg => pg.evaluate(() => [...document.querySelectorAll('.wd-langs a.wd-lang')].flatMap(a => {
  const out = [], n = a.querySelector('.wd-native'), e = a.querySelector('.wd-name'), t = a.querySelector('.tag');
  if (e) out.push([a.textContent.trim().slice(0, 24), Math.round(e.getBoundingClientRect().left - n.getBoundingClientRect().right)]);
  if (t) out.push([a.textContent.trim().slice(0, 24) + ' (due)', Math.round(t.getBoundingClientRect().left - (e || n).getBoundingClientRect().right)]);
  return out;
}).filter(([, gap]) => gap < 4));
// the same name twice ("English English") -> the rows that say it
const twice = pg => pg.evaluate(() => [...document.querySelectorAll('.wd-langs a.wd-lang')].filter(a =>
  a.querySelector('.wd-name') && a.querySelector('.wd-name').textContent === a.querySelector('.wd-native').textContent)
  .map(a => a.textContent.trim()));
// "glossed in …" on a phone: a finger's height -> the links shorter than 44 px
const short = pg => pg.evaluate(() => [...document.querySelectorAll('.wd-also')].map(a => Math.round(a.getBoundingClientRect().height)).filter(h => h < 44));
// A TICK OF "SETTINGS OF THIS PAIR" (finding 4): the box and its words on one line, the whole row the tap target
const ticks = pg => pg.evaluate(() => [...document.querySelectorAll('.wd-settings .wd-check')].map(l => {
  const b = l.querySelector('input').getBoundingClientRect(), t = l.querySelector('span').getBoundingClientRect();
  const r = l.getBoundingClientRect();
  return {row: l.getAttribute('data-setting'), oneLine: b.top < t.bottom && t.top < b.bottom && t.left > b.right,
          height: Math.round(r.height), box: Math.round(b.width)};
}));
async function open(ctx, path, label) {
  const page = await ctx.newPage();
  watch(page, label || path);
  await page.goto(B + path);
  return page;
}
const sideways = page => page.evaluate(() => document.scrollingElement.scrollWidth - innerWidth);
const cur = page => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
const seqOf = page => page.evaluate(() => window.ParsehWords && ParsehWords.study ? ParsehWords.study.seq() : 0);
// Next, and the exercise after it: the page's own count of exercises shown says when it has come
async function nextOne(page) {
  const s = await seqOf(page);
  await page.locator('#btn-next').click();
  await until(async () => (await seqOf(page)) > s && await cur(page), 'the next exercise', {ms: 8000});
  return await cur(page);
}
/* The line under a cloze's bank, where it is drawn: its words, under the bank, inside the screen; null where none is. */
const bankHint = page => page.evaluate(() => {
  const F = '#study-stage .exercise[data-subtype="fill-blanks"]';
  const bank = document.querySelector(F + ' .ex-bank'), h = document.querySelector(F + ' .ex-bank-hint');
  if (!bank) return 'no bank on the stage';
  if (!h || !h.getClientRects().length || getComputedStyle(h).visibility !== 'visible') return null;
  const b = bank.getBoundingClientRect(), r = h.getBoundingClientRect();
  return {text: h.textContent.trim(), under: r.top >= b.bottom - 1, inside: r.left >= 0 && r.right <= innerWidth};
});
const toast = (page, re) => until(() => page.locator('.wd-toast').textContent().then(t => re.test(t) && t).catch(() => false), 'the line ' + re, {ms: 8000});
const verdict = (page, re) => until(() => page.locator('#study-result').textContent().then(t => re.test(t) && t).catch(() => false), 'the verdict ' + re, {ms: 8000});

try {
browser = await chromium.launch({executablePath: bin, headless: true});

/* ====== a) the hub ====== */
console.log('a) the hub: its doors (serve.py HUB_ORDER), the Words door and its count');
{
  const ctx = await ctxOf('desk');
  const page = await open(ctx, '/', 'hub');
  await page.waitForSelector('.hub-browser template[data-hub-count="nwdue"][data-filled]', {state: 'attached'});
  const doors = page.locator('.hub-browser .doors > a.door');
  // a0.8.7: eight doors, the Dictionary's drawn only where its door is merged (serve.py HUB_HAS)
  const dict = await page.evaluate(() => fetch('/dictionary/api/online?lang=fa').then(r => r.status === 200, () => false));
  const want = ['/books/', '/youtube/', '/texts/', '/words/', ...(dict ? ['/dictionary/'] : []), '/studio/', '/exercises/', '/later/'];
  eq(await doors.evaluateAll(ds => ds.map(d => d.getAttribute('href'))), want, 'the main doors in serve.py HUB_ORDER');
  const rows = async () => Object.values((await doors.evaluateAll(ds => ds.map(d => Math.round(d.getBoundingClientRect().top))))
    .reduce((m, t) => { m[t] = (m[t] || 0) + 1; return m; }, {}));
  const by = n => Array.from({length: Math.ceil(want.length / n)}, (_, i) => Math.min(n, want.length - i * n));
  eq(await rows(), by(4), '1280px: four to a row');
  await page.setViewportSize({width: 800, height: 900});
  eq(await rows(), by(2), '800px: two to a row');
  await page.setViewportSize({width: 500, height: 900});
  eq(await rows(), by(2), '500px: two to a row still');
  const w = page.locator('.hub-browser a.door[href="/words/"]');
  eq([await w.locator('.dname').textContent(), await w.locator('.dfa').textContent()], ['Words', 'واژه‌ها'], 'the door reads واژه‌ها / Words');
  eq(await w.locator('.tag').evaluate(t => [t.getAttribute('data-count-kind'), t.textContent]), ['due', '0 due'],
     'its count is a tag of kind "due", 0 before anything is studied');
  await ctx.close();
  for (const [width, cols] of [[390, 2], [700, 2]]) {
    const c = await ctxOf(width === 390 ? 'phone' : {viewport: {width, height: 900}, mobileMode: true});
    const m = await open(c, '/', 'mobile hub ' + width);
    await m.waitForSelector('.hub-mobile a.m-door[href="/words/"] .tag');
    const lefts = await m.locator('.hub-mobile .m-doors > a.m-door').evaluateAll(ds => ds.map(d => Math.round(d.getBoundingClientRect().left)));
    eq([lefts.length, new Set(lefts).size], [want.length, cols], `the mobile hub at ${width}px: ${want.length} doors in ${cols} columns`);
    await c.close();
  }
}

/* ====== b) the door and a pair ====== */
console.log('b) the door, a pair, Get them, Build');
const desk = await ctxOf('desk', 'it');
{
  const page = await open(desk, '/words/', 'door');
  await page.waitForURL(/\/words\/it-en\/$/);
  assert(true, 'the door sends the hub\'s chosen language (Italian) to its pair, glossed in English');
  await page.waitForSelector('[data-levels] li');
  eq(await page.locator('[data-levels] li .wd-rname').allTextContents(), ['Level 1', 'Level 2'], 'one row per band: level 1 and level 2');
  const l1 = await page.locator('[data-levels] li[data-level="1"] .wd-rcount').textContent();
  assert(/^10 words · 10 new · 0 learning · 0 known$/.test(l1), 'a band says its words, new, learning and known: ' + l1);
  assert(/3 smaller topics not shown/.test(await page.locator('[data-hidden]').textContent()), 'topics too small to offer are counted, not shown');
  { const t0 = await page.locator('[data-status] p').first().textContent(); assert(/^Ready/.test(t0), 'the pack is ready: ' + t0);
    // what it really used, each source by name (a0.8.0 review, point 8)
    assert(/senses split by translation with the dictionary’s help|senses split by translation with the dictionary's help/.test(t0) &&
           /topics from WordNet/.test(t0) && /sentences through a third language/.test(t0) && /your own glossed chunks/.test(t0) &&
           !/Wiktionary/.test(t0), 'and says which sources and helps its words have: ' + t0); }
  await shot(page, 'b1-pair');
  // up from a pair: the list of every language, not /words/ (which would send the chosen language straight back)
  await page.locator('h1 a.wd-up').click();
  await page.waitForSelector('.wd-langs li');
  assert(/\/words\/\?all$/.test(page.url()) && await page.locator('.wd-langs a.wd-lang[href="/words/it-en/"]').count() === 1,
         'up from a pair: every language, Italian among them (' + page.url() + ')');
  eq(await touching(page), [], 'each language\'s own name and its English one apart, on the computer');
  eq(await twice(page), [], 'no language named twice ("English English")');
  await page.goto(B + '/words/de-en/');
  await page.locator('[data-get-corpus]').click();
  await page.waitForSelector('.wd-sheet [data-dl]');
  eq(await page.locator('.wd-sheet [data-dl]').textContent(), '13 MB', 'Get them: the size is said before anything starts (the stand-in\'s 12 MiB, said in MB as Settings says it)');
  assert(/This computer has .* free\./.test(await page.locator('.wd-sheet [data-room]').textContent()), 'and the room there is');
  await page.locator('.wd-sheet .wd-x').click();
  await page.goto(B + '/words/ja-en/');
  await page.locator('[data-wd-build]').click();
  await until(() => page.locator('[data-wd-build-line] span').textContent().then(t => /Reading the sentences/.test(t)).catch(() => false), 'the build\'s line', {ms: 8000});
  assert(true, 'Build the practice pack: the task\'s line is drawn ("Reading the sentences …")');
  await page.waitForSelector('[data-levels] li', {timeout: 20000});
  assert(true, 'and when it is done the pair has its levels');
  await page.close();
}

/* ====== c) settings and + Add a word ====== */
console.log('c) settings and + Add a word');
{
  const page = await open(desk, '/words/it-en/', 'pair');
  await page.waitForSelector('.wd-settings');
  // FOLDED EVERYWHERE (a0.8.5 UI review, D3): its summary says what it offers instead
  eq(await page.locator('details[data-wd-sources]').evaluate(d => d.open), false, 'on a computer too "Where the levels come from" is folded');
  await page.locator('.wd-settings summary').click();
  const tk = await ticks(page);
  // two ticks: "Build the sentence" and "the whole sentence" are rows of "Types of exercise" since a0.8.1 (lane D, WS6)
  assert(tk.length === 2 && tk.every(t => t.oneLine && t.height >= 44), 'each tick beside its words, the row 44 px: ' + JSON.stringify(tk));
  // ONE NAME FOR THE PLACEMENT TEST (finding 17): the card, its button and its sheet
  eq([await page.locator('[data-wd-placement] h2').textContent(), await page.locator('[data-place]').textContent()],
     ['The placement test', 'Take the placement test'], 'the card and its button call it the placement test');
  await page.locator('[data-place]').click();
  await page.waitForSelector('.wd-sheet [data-qq]');
  eq(await page.locator('.wd-sheet-head h2').textContent(), 'The placement test', 'and so does its sheet');
  await page.locator('.wd-sheet .wd-x').click();
  await page.locator('[data-setting="cards"] select').selectOption('flip');
  await until(async () => (await api('/words/api/state?code=it&gloss=en')).json.settings.cards === 'flip', 'the setting', {ms: 5000});
  assert(true, 'a setting changed on the page is the store\'s (cards: flip)');
  await page.locator('[data-wd-add-here]').click();
  const q = page.locator('[data-add-q]');
  eq(await q.evaluate(i => ['autocorrect', 'autocapitalize', 'autocomplete', 'spellcheck'].map(a => i.getAttribute(a))),
     ['off', 'off', 'off', 'false'], 'the typed field turns autocorrect, capitals, suggestions and spelling off');
  await q.fill('mela');
  await page.locator('[data-add-look]').click();
  await page.waitForSelector('.wd-cand .wd-chip');
  eq(await page.locator('.wd-cand .wd-chip').allTextContents(), ['apple'], 'its translations as chips');
  await page.locator('.wd-cand .wd-chip').first().click();
  await page.locator('[data-add-go]').click();
  await until(() => page.locator('[data-add-q]').inputValue().then(v => v === ''), 'the field emptied', {ms: 5000});
  assert(true, 'added, and the field is empty for the next one');
  await q.fill('mela');
  await page.locator('[data-add-look]').click();
  await page.waitForSelector('.wd-cand [data-already]');
  // added and not yet shown, it has no review to bring forward: it is first in the next session already (lane L)
  assert(/comes first in the next session/.test(await page.locator('.wd-cand [data-already]').textContent()) &&
         !(await page.locator('[data-bring]').count()), 'typed again: "you added this word already", first in the next session');
  await page.locator('.wd-sheet-acts button').click();
  await page.waitForSelector('[data-topics] li[data-topic="added"]', {state: 'attached'});      // in the folded menu (a0.8.1)
  assert(/^1 word/.test(await page.locator('[data-topics] li[data-topic="added"] .wd-rcount').textContent()), '"Added by me" is a topic of its own');
  await page.close();
}

/* ====== d) studying ====== */
console.log('d) studying');
{
  const page = await open(desk, '/words/it-en/study', 'study');
  // a mouse's drag off, so the bank is answered through the blank's cloud, as a finger answers it
  await page.evaluate(() => { try { localStorage.setItem('parseh_exercise_drag', '0'); } catch (e) {} });
  await page.reload();
  await until(() => cur(page), 'the first exercise', {ms: 10000});
  let r = await cur(page);
  eq([r.kind, r.unit, r.graded], ['added', 'mela', 'self'], 'the word added by hand comes first, as a flip card (the setting)');
  await page.locator('#btn-show').click();
  await page.waitForSelector('#rating-bar:not([hidden])');
  const ivl = await page.locator('#rating-bar [data-rating="good"] .dk-ivl').textContent();
  assert(ivl.length > 0, 'Show answer: the four ratings, each with its interval (Good: ' + ivl + ')');
  await page.locator('#rating-bar [data-rating="good"]').click();
  has(await verdict(page, /^Good/), /^Good/, 'rated Good, and said so');
  // COMPREHENSION FIRST LASTS (lane L, point 5): the pair's first answer leaves its Settings at "from the word to
  // the meaning" -- it does not end there -- and the learner turns to production on the pair's page
  {
    const p2 = await open(desk, '/words/it-en/', 'pair direction');
    await p2.waitForSelector('.wd-settings');
    await p2.locator('.wd-settings summary').click();
    const sel = p2.locator('[data-setting="direction"] select');
    eq(await sel.inputValue(), 'comprehension', 'after the first answer the pair stays from the word to the meaning, its Settings say so');
    await sel.selectOption('production');
    await until(async () => (await api('/words/api/state?code=it&gloss=en')).json.settings.direction === 'production', 'production', {ms: 5000});
    await p2.close();
  }
  const met = new Set(['flashcard']);
  let wrongDone = false;
  for (let n = 0; n < 10 && !(met.has('bank') && met.has('choice') && wrongDone); n++) {
    r = await nextOne(page);
    const ex = page.locator('#study-stage .exercise').first();
    const prim = await ex.getAttribute('data-primitive'), sub = await ex.getAttribute('data-subtype');
    if (sub === 'fill-blanks' && await page.locator('#study-stage .ex-bank').count()) {
      const wrong = !wrongDone;
      // a computer picks a word of the bank and then its blank: no line under the bank says otherwise
      if (!met.has('bank')) eq(await bankHint(page), null, 'a computer: no line under a cloze\'s bank (a word is picked, then its blank)');
      await page.locator('#study-stage .ex-blank').first().click();
      await page.waitForSelector('#study-stage .ex-cloud .ex-cloud-pick');
      const picks = page.locator('#study-stage .ex-cloud .ex-cloud-pick');
      const words = (await picks.allTextContents()).map(s => s.trim());
      await picks.nth(wrong ? words.findIndex(x => x !== r.answer) : words.indexOf(r.answer)).click();
      await page.locator('#btn-check').click();
      if (wrong) {
        has(await verdict(page, /^Not quite\. The answer: /), /^Not quite\. The answer: /, 'a bank cloze answered wrong: "Not quite", with the answer');
        await page.locator('#btn-override').click();
        has(await verdict(page, /^Counted as right\. (Good|Easy)/), /^Counted as right\. (Good|Easy)/, '"I was right" counts it as right, in one tap');
        const w = (await api('/words/api/word?code=it&gloss=en&key=' + encodeURIComponent(r.unit))).json;
        assert(w.units.some(u => u.answers >= 1), 'and the answer is in the word\'s schedule at once');
        wrongDone = true;
        // the rest in the other direction: from the word to its meaning
        await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {direction: 'comprehension'}});
      } else {
        has(await verdict(page, /^Right\. (Easy|Good)/), /^Right\. (Easy|Good)/, 'a bank cloze answered through the blank\'s cloud: Right');
      }
      met.add('bank');
    } else if (prim === 'choice') {
      await page.locator('#study-stage .ex-option[data-correct="1"]').first().click();
      await page.locator('#btn-check').click();
      has(await verdict(page, /^Right\./), /^Right\./, 'a meaning choice (form ' + r.form + '): Right');
      met.add('choice');
    } else if (prim === 'flashcard') {
      await page.locator('#btn-show').click();
      await page.locator('#rating-bar [data-rating="good"]').click();
      await verdict(page, /^Good/);
    } else {
      throw Error('FAIL: an exercise this suite does not know: ' + prim + ' ' + sub);
    }
  }
  eq([...met].sort(), ['bank', 'choice', 'flashcard'], 'a flip card, a bank cloze and a meaning choice were met and answered');

  /* ====== e) the ⓘ sheet ====== */
  console.log('e) the origin sheet, Copy into a deck…, Bad sentence');
  r = await nextOne(page);
  // a card made from a Tatoeba sentence: its ⓘ sheet is the sentence's.  A picture card may carry a sentence for after
  // the answer (r.sentence) and still be made from its pictogram, and say so (a0.8.5: the card is drawn, so which
  // comes first is chance): skipped until one is the sentence's
  const fromTatoeba = x => !!(x && x.sentence && x.origin && Array.isArray(x.origin.tatoeba) && x.origin.tatoeba.length);
  for (let n = 0; n < 20 && !fromTatoeba(r); n++) {
    const seq = await page.evaluate(() => ParsehWords.study.seq());
    await page.locator('#btn-skip').click();
    await until(async () => (await page.evaluate(() => ParsehWords.study.seq())) > seq, 'the next exercise', {ms: 8000});
    r = await until(() => cur(page), 'an exercise', {ms: 8000});
  }
  assert(fromTatoeba(r), 'an exercise made from a Tatoeba sentence (' + r.unit + ', form ' + r.form + ')');
  await page.locator('#btn-origin').click();
  await page.waitForSelector('.wd-sheet');
  const links = await page.locator('.wd-sheet a[href^="https://tatoeba.org/sentences/show/"]').evaluateAll(as => as.map(a => a.getAttribute('href')));
  assert(links.length === 2 && links.every(h => /\/show\/\d+$/.test(h)), 'Tatoeba\'s two sentence numbers, each a link to tatoeba.org: ' + links.join(' '));
  assert(/CC BY 2\.0 FR/.test(await page.locator('.wd-sheet').textContent()), 'and the licence');
  eq(await page.locator('.wd-sheet a', {hasText: 'The word’s page'}).count(), 1, 'and a link to the word\'s page');
  await shot(page, 'e1-origin');
  // Escape closes the sheet and gives the focus back to the ⓘ that opened it (a0.8.5's look-and-use review)
  await until(() => page.evaluate(() => !!(document.activeElement && document.activeElement.closest('.wd-sheet'))), 'the focus in the sheet', {ms: 4000});
  await page.keyboard.press('Escape');
  await until(() => page.locator('.wd-sheet').count().then(n => n === 0), 'the sheet closed by Escape', {ms: 4000});
  eq(await page.evaluate(() => document.activeElement && document.activeElement.id), 'btn-origin', 'Escape gives the focus back to the ⓘ');
  // and Enter on the ⓘ opens it again: a focused button's Enter is its own, not the page's Check
  const judged = () => page.evaluate(() => (document.querySelector('#study-result') || {}).textContent || '');
  const judgedBefore = await judged();
  await page.keyboard.press('Enter');
  await until(() => page.locator('.wd-sheet').count().then(n => n === 1), 'Enter on the focused ⓘ opens its sheet', {ms: 4000});
  eq(await judged(), judgedBefore, 'and checks nothing');
  await page.locator('.wd-sheet [data-keep]').click();
  await page.waitForSelector('.wd-sheet [data-deck]');
  eq(await page.locator('.wd-sheet [data-deck] option').first().textContent(), 'A new deck: Words · Italian', 'Copy into a deck…: a deck named for Words in Italian by default');
  await page.locator('.wd-sheet [data-keep-go]').click();
  await toast(page, /^Copied into Words · Italian\.$/);
  const decks = (await api('/exercises/api/decks')).json;
  const wd = (decks.decks || decks).filter(d => d.name === 'Words · Italian');
  eq([wd.length, wd[0] && wd[0].lang, wd[0] && wd[0].counts.total], [1, 'it', 1], 'it is an exercise of an ordinary Italian deck of the Exercises door');
  const items = ((await api(`/exercises/api/decks/${wd[0].folder}/${wd[0].slug}`)).json || {}).items || [];
  assert(items.length === 1 && /Tatoeba #\d+ by \w+/.test(items[0].footnotes || ''), 'with its origin in its footnotes: ' + (items[0] && items[0].footnotes));
  const ref = r.sentence, unit = r.unit;
  await page.locator('#btn-origin').click();
  await page.locator('.wd-sheet [data-bad]').click();
  await toast(page, /will not be used again/);
  const word = (await api('/words/api/word?code=it&gloss=en&key=' + encodeURIComponent(unit))).json;
  assert(word.sentences.some(s => s.ref === ref && s.blocked), 'Bad sentence: that pair is on the blocked list (' + ref + ')');
  await until(async () => { const c = await cur(page); return c && c.sentence !== ref ? c : null; }, 'a new exercise', {ms: 8000});
  await sleep(200);
  assert((await cur(page)).sentence !== ref, 'and a new exercise comes, not from that sentence');
  await page.close();
}

/* ====== f) a word's page ====== */
console.log('f) a word\'s page');
{
  const page = await open(desk, '/words/it-en/word/cane', 'word');
  await page.waitForSelector('.wd-sent');
  eq(await page.locator('.wd-list li b').first().textContent(), 'dog', 'its senses: dog');
  eq(await page.locator('.wd-sent').count(), 4, 'its four sentences');
  const piv = await page.locator('.wd-sent', {hasText: 'Mio fratello'}).locator('.wd-origin').textContent();
  assert(/through French: “Mon frère a un petit chien\.”/.test(piv),
         'a pivoted one says the language it went through, by name, and the middle sentence: ' + piv);
  assert(/#2 by carla \(French\)/.test(piv), 'and the middle sentence\'s number and author: ' + piv);
  // Tatoeba's numbers in the page's link colour, not the browser's blue (the UI review's finding 17)
  const linkColours = await page.evaluate(() => {
    const probe = document.createElement('span');
    probe.style.color = 'var(--accent)';
    document.querySelector('.wd-main').appendChild(probe);
    const want = getComputedStyle(probe).color;
    probe.remove();
    return {want, got: [...document.querySelectorAll('.wd-origin a[href*="tatoeba.org"]')].map(a => getComputedStyle(a).color)};
  });
  assert(linkColours.got.length > 0 && linkColours.got.every(c => c === linkColours.want),
         'Tatoeba\'s links are the page\'s accent: ' + JSON.stringify(linkColours));
  await page.locator('[data-keep-ref]').first().click();
  await page.waitForSelector('.wd-sheet [data-keep-go]');
  await page.locator('.wd-sheet [data-keep-go]').click();
  has(await toast(page, /^Copied into Words · Italian\.$/), /^Copied into Words · Italian\.$/, 'Copy into a deck… from the word\'s page goes into the same deck');
  await page.close();
}

console.log('o) your own books first, said');
{
  const meta = (py) => run(PY, ['-c', `import sqlite3;c=sqlite3.connect(${JSON.stringify(TMP + '/corpus/it-en.words.db')});${py};c.commit()`]);
  const was = (await api('/words/api/state?code=it&gloss=en')).json.settings.lowest_source;
  let page = await open(desk, '/words/it-en/', 'own first');
  await page.waitForSelector('.wd-settings');
  await page.locator('.wd-settings summary').click();
  const sel = page.locator('[data-setting="lowest_source"] select');
  eq(await sel.locator('option').evaluateAll(os => os.map(o => o.value)), ['1', '2', '4', '5', '6'],
     '"The sentences the door may use" offers no 3: it allows what 2 allows');
  eq(await page.locator('[data-setting-hint="lowest_source"]').textContent(),
     'Your own books and videos are used at every setting: this limits the other sources. Sentences from your own ' +
     'books and videos come first; the others follow, each a little less often.', 'and says so under the choice');
  eq(await sel.getAttribute('aria-describedby'), 'wd-set-hint-lowest_source', 'tied to the choice for a screen reader');
  eq(await page.locator('[data-setting-hint="new_per_day"]').textContent(),
     'New words come at random, the commoner ones more often; reviews come in a random order.', 'New words a day says how they come');
  eq(await page.locator('[data-wd-order-new]').textContent(),
     'New words come at random, the commoner ones more often; reviews come in a random order.', 'so do the levels');
  if (await page.locator('[data-wd-shelf]').count())
    eq(await page.locator('[data-wd-order-sent]').textContent(), 'Sentences from your own books and videos come first; ' +
       'the others follow, each a little less often.', 'Your books and videos says how sentences come');
  await shot(page, 'o1-settings');
  eq((await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {lowest_source: 3}})).status, 200, 'a 3 is still kept');
  await page.reload();
  await page.waitForSelector('.wd-settings');
  eq(await page.locator('[data-setting="lowest_source"] select').inputValue(), '2', 'a stored 3 shows as 2');
  await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {lowest_source: was}});
  // A PACK BEHIND ITS SHELF: the build read the video, the shelf no longer has it
  const m = await meta(`c.execute("INSERT OR REPLACE INTO meta VALUES ('shelf_read', ?)", ('{"video:abc123": [1, "x", "Un video"]}',));c.execute("INSERT OR REPLACE INTO meta VALUES ('shelf', ?)", ('{"video:abc123": "Un video"}',))`);
  eq(m.code, 0, 'the pack says it read the video ' + m.err);
  await page.reload();
  await page.waitForSelector('[data-pack-state="behind"]');
  const line = await page.locator('[data-pack-state="behind"]').textContent();
  assert(/^The pack is behind: your books and videos changed after the pack was built \(\u2068Un video\u2069\)\. It still works; build it again to bring it up to date\.$/.test(line),
         'a pack whose shelf moved is behind and names the video: ' + line);
  assert(await page.locator('[data-wd-build]').isVisible(), 'Build it again is offered');
  eq(await page.locator('[data-wd-build]').textContent().then(t => /^Build it again/.test(t)), true, 'and says so');
  await shot(page, 'o2-behind-shelf');
  eq((await meta(`c.execute("DELETE FROM meta WHERE key IN ('shelf_read', 'shelf')")`)).code, 0, 'the pack as it was');
  await page.close();
  page = await open(desk, '/words/it-en/word/topo', 'own first word');
  await page.waitForSelector('.wd-sent');
  eq(await page.locator('.wd-sent').evaluateAll(ss => ss.map(x => x.getAttribute('data-ref'))), ['chunk:abc123:1.0', 'tatoeba:1006-5006'],
     'a word\'s page lists its sentences in the list\'s order: the video\'s chunk first');
  await page.close();
}

/* ====== g) a phone ====== */
console.log('g) a phone');
{
  const ctx = await ctxOf('phone', 'it');
  const page = await open(ctx, '/words/it-en/', 'phone pair');
  await page.waitForSelector('[data-levels] li');
  eq(await sideways(page), 0, 'the pair\'s page at 390px: nothing sideways');
  await page.locator('[data-wd-add-here]').tap();
  await page.waitForSelector('.wd-sheet');
  const sh = await page.locator('.wd-sheet').boundingBox();
  assert(Math.abs(sh.y + sh.height - 844) <= 2, 'the sheet comes up from the foot of the screen');
  await page.locator('.wd-x').tap();
  const st = await open(ctx, '/words/it-en/study', 'phone study');
  await until(() => cur(st), 'an exercise', {ms: 10000});
  eq(await sideways(st), 0, 'the study page at 390px: nothing sideways');
  assert(await st.locator('#btn-origin').isVisible(), 'the ⓘ is on the answer bar');
  await shot(st, 'g1-phone-study');
  // the app's rule 3.1: every control a finger can take, 48 px tall, on each of the door's pages
  //  (as tests/app_rules.mjs measures it: a box in each direction, a checkbox by its label, a link in running text exempt)
  const small = pg => pg.evaluate(() => {
    const out = [];
    for (const e of document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button]')) {
      if (!e.getClientRects().length || getComputedStyle(e).visibility === 'hidden') continue;
      // a card's head buttons are the renderer's: 48 px in the app mode (lib/appbar.css), as on a deck
      if (e.matches('.ex-translit-switch,.ex-card-zoom,.ex-edit,.ex-to-deck,.ex-drag-switch')) continue;
      // a sentence's own words (tap a word), the word asked in colour and a footnote's mark are inline text, as a link
      // in running text below: every card with a sentence has them (a0.8.5: the drawn word may have one first)
      if (e.matches('.wd-w,.seg-colour,.fnref') && e.closest('#study-stage')) continue;
      if (e.tagName === 'A' && e.parentElement.closest('p,li,dd,td,.sheet') &&
          e.parentElement.textContent.trim().length > e.textContent.trim().length + 20) continue;
      const lab = e.closest('label');
      const r = (lab && (e.type === 'checkbox' || e.type === 'radio') ? lab : e).getBoundingClientRect();
      if (r.width < 47.5 || r.height < 47.5)
        out.push(e.tagName.toLowerCase() + '.' + e.className + ' «' + (e.textContent || e.value || '').trim().slice(0, 20) + '» ' +
                 Math.round(r.width) + 'x' + Math.round(r.height));
    }
    return out;
  });
  const home = await open(ctx, '/words/?all', 'phone home');
  await home.waitForSelector('.wd-lang');
  eq(await touching(home), [], 'on a phone too, each language\'s own name and its English one apart (Persian, Japanese, Hindi…)');
  eq(await short(home), [], 'on a phone, each "glossed in …" link a finger\'s height');
  // THE PAIR'S PAGE SHORTER ON A PHONE (finding 17): "Where the levels come from" and "A machine's reading" fold there
  eq(await page.locator('details[data-wd-sources]').evaluate(d => d.open), false, 'a phone: "Where the levels come from" folded');
  const mc = page.locator('details[data-wd-machine-card]');
  if (await mc.count()) eq(await mc.evaluate(d => d.open), false, 'and "A machine\'s reading"');
  await page.locator('details[data-wd-sources] > summary').tap();
  eq(await page.locator('details[data-wd-sources]').evaluate(d => d.open), true, 'a tap opens it');
  // SETTINGS OF THIS PAIR at 390px (finding 4): each tick and its words one row, the row a finger's height
  await page.locator('.wd-settings > summary').tap();
  const tk = await ticks(page);
  assert(tk.length === 2 && tk.every(t => t.oneLine && t.height >= 44 && t.box >= 18),
         'every tick beside its words on one row, the row at least 44 px: ' + JSON.stringify(tk));
  for (const [name, pg] of [['the home', home], ['the pair\'s page', page], ['the study page', st]])
    eq(await small(pg), [], name + ' at 390px: every control 48 px tall');
  // A PHONE'S BANK IS READ, ITS BLANKS ARE TAPPED (the owner, a0.8.4): one line under a cloze's bank says so.  The
  // pair asks from the meaning to the word for it (a cloze), and is put back as it was
  await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {direction: 'production', typed: false}});
  const cz = await open(ctx, '/words/it-en/study', 'phone cloze');
  await until(() => cur(cz), 'an exercise', {ms: 10000});
  for (let n = 0; n < 30 && !(await cz.locator('#study-stage .exercise[data-subtype="fill-blanks"] .ex-bank').count()); n++) {
    const s = await seqOf(cz);
    await cz.locator('#btn-skip').tap();
    await until(async () => (await seqOf(cz)) > s && await cur(cz), 'the next exercise', {ms: 8000});
  }
  eq(await bankHint(cz), {text: 'Tap a blank to choose its word.', under: true, inside: true},
     'a phone: one line under a cloze\'s bank, the blanks are what is tapped');
  await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {direction: 'comprehension', typed: null}});
  await ctx.close();
}

/* ====== j) the review's points (a0.8.0): the sentence's reading, keep on form 1, added first, typed is yours,
   build the sentence in Japanese, a second human translation ====== */
console.log('j) reading and transliteration, keep on form 1, added first, typed is yours, Japanese build, form 4');
{
  // A word made mature in the tree, with `k` answers behind it: the exercise's draw is seeded by the word, the
  // day and the answers, so the suite asks the door (the real next()) which k gives the form it drives.  The day in
  // that seed is fixed by tests/words_harness.py (SEED_DAY): the same k is found whatever day the suite runs.
  const old = '2026-01-10T09:00:00+00:00';
  const mature = (head, k) => JSON.stringify({head, trans: '', level: 1, rank: 40, introduced: old,
    state: {state: 'review', due: '2026-01-11T09:00:00+00:00', step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: old},
    history: Array.from({length: k}, (_, i) => ({at: `2026-01-0${1 + (i % 9)}T09:00:00+00:00`, rating: 'good', result: 'right',
                                                 before: 'review', form: 2, ref: '', trans: ''}))});
  const sched = (pair, key) => `${TMP}/words/${pair}/schedule/${encodeURIComponent(key)}.json`;
  async function drawn(pair, key, want, k0 = 0, make = mature) {
    const [code, gloss] = pair.split('-');
    await Deno.mkdir(`${TMP}/words/${pair}/schedule`, {recursive: true});
    for (let k = k0; k < k0 + 60; k++) {
      await Deno.writeTextFile(sched(pair, key), make(key, k));
      const r = (await api('/words/api/next', {code, gloss, filter: {}})).json;
      if (r && r.unit === key && want(r)) { console.log(`     (${pair} ${key}: drawn after ${k - k0 + 1} of at most 60 tries)`); return r; }
    }
    throw Error(`FAIL: ${pair} ${key}: the wanted form was never drawn`);
  }
  async function studyFirst(ctx, path, label) {
    const page = await open(ctx, path, label);
    await until(() => cur(page), 'the first exercise', {ms: 10000});
    return page;
  }

  // PERSIAN: the transliteration of the target sentence, a gap where the blank is, hidden by Hide transliterations
  await api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'production'}});
  // THE NEXT NEW WORD IS DRAWN (a0.8.5, own books first C): a word with a sentence is reached by moving the pair's
  // seed -- نان written as a review due far ahead, more answers behind it each try -- as tests/words_sentence.mjs does
  await Deno.mkdir(`${TMP}/words/fa-en/schedule`, {recursive: true});
  for (let k = 1, ok = false; !ok; k++) {
    if (k > 60) throw Error('FAIL: fa-en: no seed gave a new word with a sentence');
    await Deno.writeTextFile(sched('fa-en', 'نان'), mature('نان', k).replace('"due":"2026-01-11T09:00:00+00:00"', '"due":"2099-01-01T09:00:00+00:00"'));
    const x = (await api('/words/api/next', {code: 'fa', gloss: 'en', filter: {}})).json;
    ok = !!(x && x.form === 1 && x.sentence);
  }
  let page = await studyFirst(desk, '/words/fa-en/study', 'fa study');
  let r = await cur(page);
  eq([r.form, r.direction], [1, 'production'], 'Persian: a new word is a bank cloze');
  const tl = page.locator('#study-stage .ex-said.ex-card-transliteration');
  const line = await tl.textContent();
  assert(/^(___ man dar xāne xāb ast\.|man in kār rā ___ emruz\.)$/.test(line),
         'the Persian sentence\'s transliteration under it, the blank a gap: ' + line);
  assert(!/sag|kon/.test(line), 'the line never says the answer');
  eq(await tl.evaluate(e => getComputedStyle(e).direction), 'ltr', 'the transliteration reads left to right');
  await page.locator('#study-stage .ex-translit-switch').click();
  assert(!(await tl.isVisible()), 'Hide transliterations hides it');
  await page.locator('#study-stage .ex-translit-switch').click();
  assert(await tl.isVisible(), 'and Show transliterations brings it back');
  // which of the word's two sentences is drawn is seeded by the day (wordstore.next): each is checked as what it
  // is -- the dog's sentence holds a harder word, the other none -- so neither day passes on an assertion skipped
  eq((r.help || []).length > 0, /xāb/.test(line), 'Persian: a harder word is marked exactly when the sentence holds one (' +
     (/xāb/.test(line) ? 'the dog\'s sentence, خواب' : 'the other sentence, none') + ')');
  if ((r.help || []).length) {
    // the dog's sentence holds a harder word, خواب: marked in its right-to-left run, its meaning on a click
    const help = page.locator('#study-stage .wd-help');
    eq([await help.textContent(), await help.evaluate(e => getComputedStyle(e).direction)], ['خواب', 'rtl'],
       'Persian: the harder word is marked inside its right-to-left run');
    await help.click();
    eq(await page.locator('#study-stage .wd-help-says').textContent(), 'خواب — sleep', 'a click shows its meaning');
    await help.focus();
    await page.keyboard.press('Enter');
    assert(await page.locator('#study-stage .wd-help-says').isHidden() && !(await page.locator('#study-result').isVisible()),
           'Enter on it hides the meaning again and checks nothing');
  }
  await shot(page, 'j1-persian-translit');
  await page.close();

  // ITALIAN, FORM 4: a second human translation (the pack's alt) is accepted as a match
  await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {direction: 'production', cards: 'typed'}});
  r = await drawn('it-en', 'cane', x => x.form === 4 && /red sofa/.test(x.markdown));
  assert(/Sul divano rosso dorme il cane\./.test(r.markdown), 'the full sentence lists every known human translation');
  page = await studyFirst(desk, '/words/it-en/study', 'form 4');
  eq([(await cur(page)).unit, (await cur(page)).form], ['cane', 4], 'the study page draws the same full sentence');
  await page.locator('#study-stage .ex-translate-input').fill('Sul divano rosso dorme il cane.');
  await page.locator('#btn-check').click();
  has(await verdict(page, /^Right\./), /^Right\./, 'a second human translation typed whole is right');
  await page.close();

  // KEEP ON FORM 1, on the word's page: production stays on the bank cloze, whatever the stage
  page = await open(desk, '/words/it-en/word/cane', 'word form1');
  const kb = page.locator('[data-wd-form1]');
  eq(await kb.textContent(), 'Let me choose this word, not type it', 'the word\'s page offers to choose the word, not type it');
  eq(await page.locator('[data-wd-form1-say]').textContent(), 'You type this word once you know it a little.', 'and says what is on now');
  await kb.click();
  await until(() => kb.textContent().then(t => t === 'Ask me to type this word again'), 'the button turned', {ms: 5000});
  eq(await page.locator('[data-wd-form1-say]').textContent(), 'You choose this word from four, and never type it.', 'the line says what is on now');
  let w = (await api('/words/api/word?code=it&gloss=en&key=cane')).json;
  assert(w.units.every(u => u.form1), 'kept in the word\'s schedule file');
  let caneDrawn = 0;
  for (let k = 0; k < 8; k++) {
    await Deno.writeTextFile(sched('it-en', 'cane'), JSON.stringify(Object.assign(JSON.parse(mature('cane', k)),
      {form1: JSON.parse(await Deno.readTextFile(sched('it-en', 'cane'))).form1 || {on: true, at: old}})));
    const x = (await api('/words/api/next', {code: 'it', gloss: 'en', filter: {}})).json;
    if (x.unit === 'cane') { caneDrawn++; eq(x.form, 1, `a mature word kept on the bank: form 1 (${k} answers behind it)`); }
  }
  // the loop above asserts only when cane is the word drawn: it must have been, or it held nothing
  eq(caneDrawn, 8, 'cane, the one word due, was drawn each of the 8 times, each time a bank cloze');
  await page.close();
  // one of the learner's own chunks names the video it came from and where in it, on a phone in the app mode (its
  // cookie shown to the page as d) below does) as on the computer; and the pack's card names its sources there too
  {
    const ctx = await ctxOf('phone', 'it');
    await ctx.addInitScript(() => {
      const d = Object.getOwnPropertyDescriptor(Document.prototype, 'cookie');
      Object.defineProperty(document, 'cookie', {configurable: true, set(v) { d.set.call(document, v); },
        get() { const c = d.get.call(document); return c + (c ? '; ' : '') + 'parseh_app=android'; }});
    });
    const pp = await open(ctx, '/words/it-en/', 'phone app pair');
    await pp.waitForSelector('[data-pack-state="current"]');
    assert(/topics from WordNet/.test(await pp.locator('[data-pack-state="current"]').textContent()),
           'in the app: the pack\'s card names where its topics come from');
    eq(await sideways(pp), 0, 'the pair\'s page in the app at 390px: nothing sideways');
    await pp.close();
    const tp = await open(ctx, '/words/it-en/word/topo', 'phone word chunk');
    await tp.waitForSelector('.wd-sent');
    const own = await tp.locator('.wd-sent', {hasText: 'molto piccolo'}).locator('.wd-origin').textContent();
    assert(/your own video/.test(own) && /from the video Un video, line 2, chunk 1/.test(own),
           'a chunk of the learner\'s says it came from a video, which, and where: ' + own);
    eq(await sideways(tp), 0, 'the word\'s page at 390px: nothing sideways');
    await ctx.close();
  }
  // ... and from the ⓘ sheet, on a phone: one button that says what it does, and back
  {
    const ctx = await ctxOf('phone', 'it');
    const st = await studyFirst(ctx, '/words/it-en/study', 'phone form1');
    eq((await cur(st)).unit, 'cane', 'the kept word is the one due');
    eq(await sideways(st), 0, 'at 390px: nothing sideways');
    await st.locator('#btn-origin').tap();
    const b = st.locator('.wd-sheet [data-wd-form1]');
    eq(await b.textContent(), 'Ask me to type this word again', 'the ⓘ sheet offers to type the word again');
    await b.tap();
    await toast(st, /type this word again/i);
    w = (await api('/words/api/word?code=it&gloss=en&key=cane')).json;
    assert(w.units.every(u => !u.form1), 'and lets it be typed again');
    await shot(st, 'j2-phone-form1');
    await ctx.close();
  }

  // AN ADDED WORD COMES FIRST, before the reviews due; a meaning typed is named as the learner's own
  assert((await api('/words/api/state?code=it&gloss=en')).json.counts.due >= 1, 'a review is due (cane)');
  // a word this run has not met: the new words are drawn (a0.8.5), so the session above may have met uva, the
  // rarest of the first level, and its neighbours; a word met already is not offered to add (the page says you have
  // it).  The fixture's (tests/words_fixture.py italian), rarest last
  let ADDED = null;
  for (const k of ['uva', 'mela', 'lupo', 'nuotare', 'saltare', 'camminare', 'correre']) {
    const u = (await api('/words/api/word?code=it&gloss=en&key=' + encodeURIComponent(k))).json;
    if (!(u.units || []).some(x => x.introduced || x.answers)) { ADDED = k; break; }
  }
  assert(!!ADDED, 'a word of the pack not met yet, to add by hand: ' + ADDED);
  page = await open(desk, '/words/it-en/', 'pair add');
  await page.locator('[data-wd-add-here]').click();
  await page.locator('[data-add-q]').fill(ADDED);
  await page.locator('[data-add-look]').click();
  await page.waitForSelector('.wd-cand [data-own]');
  await page.locator('.wd-cand [data-own]').fill('a bunch of grapes');
  await page.locator('[data-add-go]').click();
  has(await toast(page, new RegExp('^Added: ' + ADDED + ' — it comes first in the next session\\.$')), new RegExp('^Added: ' + ADDED + ' — it comes first in the next session\\.$'), 'added: "it comes first in the next session"');
  await page.close();
  page = await studyFirst(desk, '/words/it-en/study', 'added first');
  r = await cur(page);
  eq([r.kind, r.unit], ['added', ADDED], 'the added word is first, before the review due');
  await page.locator('#btn-origin').click();
  await page.waitForSelector('.wd-sheet');
  assert(/both typed by you/.test(await page.locator('.wd-sheet-body').textContent()),
         'the ⓘ sheet names the pair the learner typed as theirs: ' + (await page.locator('.wd-sheet-body p').first().textContent()));
  await page.locator('.wd-sheet .wd-x').click();
  await page.close();

  // JAPANESE: the sentence's kana under it (a gap at the blank), and build the sentence cut into its pieces
  await api('/words/api/settings', {code: 'ja', gloss: 'en', changes: {direction: 'production', build_sentence: true, typed: false}});
  r = await drawn('ja-en', '犬', x => x.form === 1);
  {
    const ctx = await ctxOf('phone', 'ja');
    let st = await studyFirst(ctx, '/words/ja-en/study', 'ja reading');
    eq((await cur(st)).form, 1, 'Japanese, a bank cloze');
    const kana = await st.locator('#study-stage .ex-said-reading').textContent();
    assert(/^＿＿ ?は にわ で/.test(kana), 'the Japanese sentence\'s kana under it, a gap at the blank: ' + kana);
    assert(!/いぬ/.test(kana), 'the kana never say the answer');
    eq(await sideways(st), 0, 'at 390px: nothing sideways');
    // A HARDER WORD, TAPPED FOR ITS MEANING (A5): 庭 is a run of characters in an unspaced sentence; the word itself
    // is the control, 48 px on a touch screen, and its meaning comes on a line under the sentence; it is no hint
    {
      const help = st.locator('#study-stage .wd-help');
      eq([await help.count(), await help.textContent()], [1, '庭'], 'Japanese: the harder word 庭 is marked in the sentence');
      const box = await help.boundingBox();
      // a0.8.1 (workstream 5): every word of the sentence is a control now, so the harder word is 48 px tall but no
      // wider than itself -- widened, it took the taps of the characters beside it (は, で), which open their own entry
      const overlap = await st.evaluate(() => {
        const h = document.querySelector('#study-stage .wd-help').getBoundingClientRect();
        return [...document.querySelectorAll('#study-stage .wd-w')].map(w => w.getBoundingClientRect())
          .filter(r => r.top < h.bottom && h.top < r.bottom && r.left < h.right - 0.5 && h.left < r.right - 0.5).length;
      });
      assert(box.height >= 47.5 && overlap === 0, 'its tap area is 48 px tall and takes no neighbour\'s: ' + JSON.stringify(box));
      assert(await st.locator('#study-stage .wd-help-says').isHidden(), 'its meaning waits for a tap');
      await help.tap();
      eq([await st.locator('#study-stage .wd-help-says').textContent(), await help.getAttribute('aria-expanded')],
         ['庭 — garden', 'true'], 'a tap shows its meaning under the sentence');
      eq(await st.evaluate(() => document.querySelector('#study-stage .exercise').dataset.hintUsed || ''), '',
         'and it is no hint for the word asked');
      assert(await st.locator('#btn-check').isVisible() && !(await st.locator('#study-result').isVisible()),
             'nor an answer');
      await shot(st, 'j3b-phone-help');
      await help.tap();
      assert(await st.locator('#study-stage .wd-help-says').isHidden(), 'a second tap hides it');
    }
    await shot(st, 'j3-phone-kana');
    await st.close();
    r = await drawn('ja-en', '犬', x => x.form === 3);
    st = await studyFirst(ctx, '/words/ja-en/study', 'ja build');
    eq([(await cur(st)).form, (await cur(st)).answer], [3, '犬は庭で寝ています。'], 'Japanese: build the sentence');
    const pieces = await st.locator('#study-stage .ex-sequence .ex-item > span').allTextContents();
    eq(pieces.map(s => s.trim()).sort(), ['ています。', 'で', 'は', '寝', '庭', '犬'].sort(),
       'its pieces are the sentence cut as its corpus was, rejoined with nothing between them');
    eq(await sideways(st), 0, 'at 390px: nothing sideways');
    await shot(st, 'j4-phone-build');
    await ctx.close();
  }

  /* ====== l) the review's points of lane L ====== */
  console.log('l) the inner hint counts, adding a word kept on the bank or already studied, a filter holds for reviews, the sentence in view');
  // the words added by hand and still waiting come first: answered here, so what is drawn is what is asked for
  async function answerAdded(code, gloss) {
    for (let n = 0; n < 8; n++) {
      const x = (await api('/words/api/next', {code, gloss, filter: {}})).json;
      if (!x || x.kind !== 'added') return;
      await api('/words/api/answer', {code, gloss, unit: x.unit, reps: x.post.reps,
        outcome: {form: x.post.form, result: 'right', ref: x.post.ref, trans: x.post.trans}});
    }
  }
  // a word being learned (a short interval): the typed blank, with its first-letter Hint
  const learning = (head, k) => JSON.stringify(Object.assign(JSON.parse(mature(head, k)),
    {state: {state: 'review', due: '2026-01-11T09:00:00+00:00', step: 0, interval: 3, ease: 2.5, reps: 6, lapses: 0, last_review: old}}));
  // the app mode at a phone's width (as in the pack's sheet below): the cookie the app's server sets
  async function appPhone(lang, height) {
    const ctx = await ctxOf('phone', lang);
    await ctx.addInitScript(() => {
      const d = Object.getOwnPropertyDescriptor(Document.prototype, 'cookie');
      Object.defineProperty(document, 'cookie', {configurable: true, set(v) { d.set.call(document, v); },
        get() { const c = d.get.call(document); return c + (c ? '; ' : '') + 'parseh_app=android'; }});
    });
    return ctx;
  }
  await answerAdded('it', 'en');
  // THE RENDERER'S OWN HINT COUNTS (point 3): its first letter in the blank, then the right word: Hard, not Good
  for (const where of ['computer', 'app']) {
    r = await drawn('it-en', 'cane', x => x.form === 2 && /first-letter/.test(x.markdown), 0, learning);
    const ctx = where === 'app' ? await appPhone('it') : null;
    page = await studyFirst(ctx || desk, '/words/it-en/study', where + ' inner hint');
    const inner = page.locator('#study-stage .ex-hint');
    eq(await inner.count(), 1, where + ': the typed blank has its own Hint');
    if (where === 'app') {
      // A FINGER'S SIZE (the phase-2 review's A 8, B 29): the exercise's own Hint was 23 px tall on touch
      const hb = await inner.boundingBox();
      assert(hb && hb.height >= 44 && hb.width >= 44, where + ': the exercise\'s own Hint is a finger\'s size: ' + JSON.stringify(hb));
    }
    // ONE HINT BUTTON FOR ONE HINT: the page's own Hint offers only what the exercise's does not (the meaning in the
    // translation, a pictogram not shown) -- shown with something to give, hidden with nothing; never the letter
    const hx = (await cur(page)).hint || {}, rx = await cur(page);
    const more = !!(hx.gloss_hit && !/<strong>|class="seg-colour/.test(rx.html || '')) ||
      !!(hx.picture && !(await page.locator('#study-stage img[src*="/arasaac/"]').count()));
    eq(await page.locator('#btn-hint').isVisible(), more, where + ': the page\'s Hint is shown exactly when it has more than the first letter to give (' + more + ')');
    if (more) {
      await page.locator('#btn-hint').click();
      const said = await page.locator('#wd-hint').textContent();
      assert((await page.locator('#wd-hint').innerHTML()).trim() && !/It begins with/.test(said), where + ': the page\'s Hint gives its own and does not say the first letter twice: ' + said);
      await page.reload();
      await until(() => cur(page), 'the exercise again', {ms: 10000});
    }
    await (where === 'app' ? inner.tap() : inner.click());
    if (where === 'computer') {
      await page.locator('#study-stage .ex-typed-input').fill((await cur(page)).answer);
      await page.locator('#btn-check').click();
      has(await verdict(page, /^Right, after the hint\. Hard/), /^Right, after the hint\. Hard/, where + ': a right answer after the exercise\'s own Hint is "Right, after the hint. Hard"');
    } else {
      // and "I was right" after it is right after the hint too
      await page.locator('#study-stage .ex-typed-input').fill('qqq');
      await page.locator('#btn-check').tap();
      await verdict(page, /^Not quite\./);
      await page.locator('#btn-override').tap();
      has(await verdict(page, /^Counted as right\. Hard/), /^Counted as right\. Hard/, where + ': "I was right" after the exercise\'s own Hint is "Counted as right. Hard"');
    }
    eq((await api('/words/api/word?code=it&gloss=en&key=cane')).json.units[0].state, 'review', where + ': and the store has it');
    await page.close();
    if (ctx) await ctx.close();
  }

  // A PRESS IS NEVER LOST (the phase-2 review's A 1): on a big pack the answer takes a moment to be written (1.3 s
  // and once 6 s measured on the evaluation's Persian pack); "I was right" shows at once that it was taken, and a Next
  // pressed before the answer is written goes on to the next exercise, the answer counted as right
  {
    r = await drawn('it-en', 'cane', x => x.form === 2, 0, learning);
    page = await studyFirst(desk, '/words/it-en/study', 'a press while the answer is written');
    const before = (await api('/words/api/word?code=it&gloss=en&key=cane')).json.units[0].answers;
    await page.locator('#study-stage .ex-typed-input').fill('qqq');
    await page.locator('#btn-check').click();
    await verdict(page, /^Not quite\./);
    // THE STUDY PAGE'S GREY (the phase-2 review's A 18): "The pack's other words…" and their glosses are drawn in
    // the sheet's secondary grey of the palette (--graytx), not the light theme's grey the door's --dim fell back on
    if (await page.locator('[data-wd-others-go]').count()) {
      await page.locator('[data-wd-others-go]').click();
      for (const t of ['light', 'dark']) {
        await page.evaluate(t => { document.documentElement.setAttribute('data-theme', t); document.body.setAttribute('data-theme', t); }, t);
        await page.emulateMedia({colorScheme: t});
        const c = await page.evaluate(() => {
          const probe = document.createElement('span');
          probe.style.color = 'var(--graytx)';
          document.querySelector('.dk-study-page, body').appendChild(probe);
          const want = getComputedStyle(probe).color;
          probe.remove();
          return [getComputedStyle(document.querySelector('[data-wd-others-said]')).color, want];
        });
        eq(c[0], c[1], t + ': the other words\' line is in the study page\'s own grey');
      }
      await page.evaluate(() => { document.documentElement.removeAttribute('data-theme'); document.body.removeAttribute('data-theme'); });
      await page.emulateMedia({colorScheme: 'light'});
    } else skipped('the grey of the other words\' line', 'no other words for this exercise');
    await page.route('**/words/api/answer', async route => { await sleep(1500); await route.continue(); });   // the answer's write held 1.5 s: Next is pressed while it is on its way
    const s0 = await seqOf(page);
    await page.locator('#btn-override').click();
    assert(await page.locator('#btn-override').isDisabled(), '"I was right" shows at once that it was taken (pressed, not pressed twice)');
    await page.locator('#btn-next').click();
    await until(async () => (await seqOf(page)) > s0 && await cur(page), 'Next, pressed while the answer was written, goes on', {ms: 10000});
    assert(true, 'Next pressed while the answer is being written goes on once it is');
    const after = (await api('/words/api/word?code=it&gloss=en&key=cane')).json.units[0];
    eq([after.answers - before, after.state], [1, 'review'], 'and the answer was written once, counted as right');
    await page.unroute('**/words/api/answer');
    await page.close();
  }

  // THE SPOKEN TWIN IS THE SAME WORD (the phase-2 review's A 2): نون typed for نان is the word as it is said, never
  // "another word is wanted", and it is no miss (not in the error's red); a second try, nothing written
  {
    await api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'production', typed: true, cards: 'typed'}});
    r = await drawn('fa-en', 'نان', x => x.form === 6 && x.direction === 'production', 0, learning);
    page = await studyFirst(desk, '/words/fa-en/study', 'the spoken twin');
    await page.locator('#study-stage input').first().fill('نون');
    await page.locator('#btn-check').click();
    has(await verdict(page, /^The same word, spelt as it is said or as it is written: type it as it is spelt here\.$/), /^The same word, spelt as it is said or as it is written: type it as it is spelt here\.$/, 'the spoken twin is said to be the same word, never "another word is wanted"');
    eq(await page.locator('#study-result').getAttribute('class'), 'dk-result near', 'and it is drawn as a second try, not as a miss');
    await page.close();
    await Deno.remove(sched('fa-en', 'نان')).catch(() => {});   // the Persian checks below draw their own words
  }

  // THE VERDICT IN VIEW ON A PHONE (the phase-2 review's A 6, B 25): after Check the verdict, the answer and the line on
  // "I was right" end above the fixed answer bar (they stayed under it: scrollIntoView left 170 px for a 205 px bar)
  {
    const was = await Deno.readTextFile(sched('it-en', 'cane')).catch(() => null);
    r = await drawn('it-en', 'cane', x => x.form === 2, 0, learning);
    const ctx = await ctxOf('phone', 'it');
    page = await studyFirst(ctx, '/words/it-en/study', 'the verdict in view');
    await page.locator('#study-stage .ex-typed-input').fill('qqq');
    await page.locator('#btn-check').tap();
    await verdict(page, /^Not quite\./);
    await still(() => page.evaluate(() => [scrollY, Math.round(document.querySelector('#study-result').getBoundingClientRect().top)]),
                'the page scrolled to the verdict', {quiet: 300});
    const m = await page.evaluate(() => {
      const bar = document.querySelector('.dk-answerbar').getBoundingClientRect().top;
      const last = document.querySelector('[data-wd-self-rate]') || document.querySelector('#study-result');
      return {bar: Math.round(bar), res: Math.round(document.querySelector('#study-result').getBoundingClientRect().top),
              end: Math.round(last.getBoundingClientRect().bottom)};
    });
    assert(m.end <= m.bar && m.res >= 0, 'phone: the verdict and the line under it end above the answer bar: ' + JSON.stringify(m));
    await page.close();
    // A LINE THAT COMES LATE (a0.8.8): what translator reads the sentence is asked at Check and its line comes above the
    // verdict; after the scroll it left the verdict under the bar, on a slow phone or from a slow server.  Its answer
    // held here until the page has scrolled and stands: the verdict is brought back above the bar -- and where the
    // person has touched the page meanwhile, the page stays where they put it
    for (const touched of [false, true]) {
      page = await studyFirst(ctx, '/words/it-en/study', 'the late line' + (touched ? ', touched' : ''));
      let letGo;
      const held = new Promise(go => { letGo = go; });
      await page.route('**/mt/api/which*', async route => { await held; await route.continue(); });
      await page.locator('#study-stage .ex-typed-input').fill('qqq');
      await page.locator('#btn-check').tap();
      await verdict(page, /^Not quite\./);
      const where = () => page.evaluate(() => {
        const last = document.querySelector('[data-wd-self-rate]'), live = document.querySelector('#study-stage [data-wd-live]');
        return {bar: Math.round(document.querySelector('.dk-answerbar').getBoundingClientRect().top), end: Math.round(last.getBoundingClientRect().bottom),
                y: Math.round(scrollY), late: live ? Math.round(live.getBoundingClientRect().height) : 0};
      });
      const first = await still(where, 'the page scrolled to the verdict, the late line not yet there', {quiet: 300});
      assert(first.late === 0 && first.y > 0 && first.end <= first.bar, 'phone: the verdict is above the bar, and the late line is not there yet: ' + JSON.stringify(first));
      if (touched) await page.locator('#study-result').tap();
      letGo();
      await until(async () => (await where()).late > 0, 'the late line above the verdict', {ms: 10000});
      const then = await still(where, 'the page after the late line', {quiet: 300});
      if (touched) eq(then.y, first.y, 'phone: a page the person has touched is not scrolled for a late line: ' + JSON.stringify(then));
      else assert(then.end <= then.bar, 'phone: a line that comes late above the verdict leaves it above the bar: ' + JSON.stringify(then));
      await page.close();
    }
    await ctx.close();
    // the miss left cane due again: put back what it was, the checks below draw their own words
    if (was === null) await Deno.remove(sched('it-en', 'cane')).catch(() => {});
    else await Deno.writeTextFile(sched('it-en', 'cane'), was);
  }

  // ADDING A WORD KEPT ON THE BANK BEFORE IT WAS EVER STUDIED (point 4a)
  let fresh = null;
  for (const k of ['lupo', 'topo', 'cavallo', 'cagnolino']) {
    if (!((await api('/words/api/word?code=it&gloss=en&key=' + k)).json.units || []).length) { fresh = k; break; }
  }
  assert(fresh, 'a word never studied: ' + fresh);
  page = await open(desk, '/words/it-en/word/' + fresh, 'word form1 fresh');
  await page.locator('[data-wd-form1]').click();
  await until(() => page.locator('[data-wd-form1]').textContent().then(t => t === 'Ask me to type this word again'), 'chosen, not typed', {ms: 5000});
  await page.goto(B + '/words/it-en/');
  const addOne = async (word, own) => {
    await page.locator('[data-add-q]').fill(word);
    await page.locator('[data-add-look]').click();
    await page.waitForSelector('.wd-cand');
    if (await page.locator('.wd-cand [data-already]').count()) return 'already';
    if (own) await page.locator('.wd-cand [data-own]').fill(own); else await page.locator('.wd-cand .wd-chip').first().click();
    await page.evaluate(() => { const t = document.querySelector('.wd-toast'); if (t) t.textContent = ''; });   // the last one's line
    await page.locator('.wd-cand [data-add-go]').click();
    await until(async () => await page.locator('.wd-cand [data-already]').count() ||
      /^Added: /.test(await page.locator('.wd-toast').textContent().catch(() => '')), 'added or already', {ms: 8000});
    return await page.locator('.wd-cand [data-already]').count() ? 'already' : 'added';
  };
  await page.locator('[data-wd-add-here]').click();
  eq(await addOne(fresh), 'added', 'a word kept on the bank but never studied is added, not "already"');
  w = (await api("/words/api/word?code=it&gloss=en&key=" + fresh)).json;
  assert(w.units.length === 1 && w.units[0].added && w.units[0].form1, 'it is an added word, and still kept on the bank');
  // ALREADY, FOUND BY A PLAIN ADD (point 4b): a word the door's list does not have, typed with its meaning
  await page.locator('[data-add-q]').fill('');
  eq(await addOne('zzqparola', 'a made-up word'), 'added', 'a word the door does not know, with the meaning typed');
  await until(() => page.locator('[data-add-q]').inputValue().then(v => v === ''), 'the field emptied', {ms: 5000});
  eq(await addOne('zzqparola', 'a made-up word'), 'already', 'added again: the door says so');
  assert(/You added this word already: it comes first in the next session\./.test(await page.locator('.wd-cand [data-already]').textContent()),
         'a word added and not yet shown: it comes first already, with no review to bring forward');
  await answerAdded('it', 'en');
  await page.locator('[data-add-q]').fill('');
  eq(await addOne('zzqparola', 'a made-up word'), 'already', 'studied now: "already" again');
  await page.locator('.wd-cand [data-already] [data-bring]').click();
  await toast(page, /^Its next review is now\.$/);
  r = (await api('/words/api/next', {code: 'it', gloss: 'en', filter: {}})).json;
  eq([r.unit, r.kind], ['zzqparola', 'review'], '"Bring its next review forward", offered after a plain Add, brings it forward');
  await page.close();

  // A FILTER HOLDS FOR REVIEWS (point 1): a review due at level 1 is not studied under "level 2", nor counted there
  await Deno.writeTextFile(sched('it-en', 'gatto'), mature('gatto', 0));
  {
    const ctx = await appPhone('it');
    const st = await studyFirst(ctx, '/words/it-en/study?level=2', 'app level 2');
    const x = await cur(st);
    assert(!['gatto', 'zzqparola'].includes(x.unit) && x.kind !== 'review', 'level 2: the reviews due at level 1 are not shown (' + x.kind + ' ' + x.unit + ')');
    const said = await st.locator('#study-counts').textContent();
    assert(!/review/.test(said), 'level 2: nor counted at the top: ' + said);
    // a0.8.5 (the seven points, 5): an address with a level is kept as the pair's choice; Every level chosen again
    await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {study_choice: null}});
    await st.goto(B + '/words/it-en/study');
    await until(() => cur(st), 'the whole pair', {ms: 10000});
    assert(/review/.test(await st.locator('#study-counts').textContent()), 'the whole pair counts them');
    await ctx.close();
  }

  // THE SENTENCE STAYS IN VIEW ABOVE THE KEYBOARD (the smaller point): the full sentence, at a phone's width in the
  // app, with the keyboard up (the shell leaves the page 360px).  Centring the field alone, as the page did, left it
  // under the fixed answer bar at 360px and less
  r = await drawn('it-en', 'cane', x => x.form === 4);
  {
    const ctx = await appPhone('it');
    const st = await studyFirst(ctx, '/words/it-en/study', 'app form 4');
    eq((await cur(st)).form, 4, 'the full sentence');
    await st.setViewportSize({width: 390, height: 360});
    await st.evaluate(() => { document.activeElement.blur(); scrollTo(0, 0); });
    await st.locator('#study-stage .ex-translate-input').tap();
    await still(() => st.evaluate(() => [scrollY, Math.round(document.querySelector('#study-stage .ex-translate-input').getBoundingClientRect().top)]),
                'the page scrolled to the field', {quiet: 300});
    const g = await st.evaluate(() => {
      const top = document.querySelector('.m-topbar').getBoundingClientRect().bottom;
      const bar = document.querySelector('.dk-answerbar').getBoundingClientRect().top;
      const sen = document.querySelector('#study-stage .ex-translate-text').getBoundingClientRect();
      const f = document.querySelector('#study-stage .ex-translate-input').getBoundingClientRect();
      return {top: Math.round(top), bar: Math.round(bar), sen: Math.round(sen.top), fb: Math.round(f.bottom), y: Math.round(scrollY)};
    });
    assert(g.sen >= g.top - 1 && g.fb <= g.bar + 1, 'the sentence under the top bar and the field above the answer bar: ' + JSON.stringify(g));
    await shot(st, 'l1-phone-form4-keyboard');
    await ctx.close();
  }

  /* ====== m) THE a0.8.0 UI REVIEW, LANE U1: the study page and its ⓘ sheet, driven on the computer, on a phone in
     the mobile mode and in the app (findings 3, 7, 8, 9, 10, 11 and 17's study points) ====== */
  console.log('m) the study page after the UI review: what is asked, the field\'s language, the Persian blank, the bar, the sheet');
  const rect = (pg, sel) => pg.locator(sel).first().evaluate(e => { const b = e.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height}; });
  const meets = (a, b) => !(a.x + a.w <= b.x || b.x + b.w <= a.x || a.y + a.h <= b.y || b.y + b.h <= a.y);
  // every visible button of the answer bar (or of the open sheet) a box lies on
  const under = (pg, sel) => pg.evaluate(s => {
    const t = document.querySelector(s).getBoundingClientRect();
    const sheet = document.querySelector('.wd-sheet');
    return [...document.querySelectorAll(sheet ? '.wd-sheet-acts .wd-btn, .wd-sheet .wd-x' : '.dk-answerbar .btn')]
      .filter(x => x.getClientRects().length && getComputedStyle(x).visibility !== 'hidden')
      .filter(x => { const r = x.getBoundingClientRect(); return !(r.right <= t.left || r.left >= t.right || r.bottom <= t.top || r.top >= t.bottom); })
      .map(x => x.textContent.trim());
  }, sel);
  // m1) THE MEANING OF A PERSIAN WORD IS TYPED IN ENGLISH, LEFT TO RIGHT (3); the exercise says "Type the meaning",
  //     the Persian word in colour as an Italian one is (10); one Note, unnumbered and flush to the start (17)
  await api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'comprehension', typed: true, cards: 'typed'}});
  r = await drawn('fa-en', 'گربه', x => x.form === 6 && x.judge_lang === 'en');
  for (const where of ['computer', 'mobile', 'app']) {
    const ctx = where === 'computer' ? null : where === 'app' ? await appPhone('fa') : await ctxOf('phone', 'fa');
    const page = await studyFirst(ctx || desk, '/words/fa-en/study', 'U1 meaning ' + where);
    eq([(await cur(page)).unit, (await cur(page)).form], ['گربه', 6], where + ': the Persian word\'s meaning, typed');
    eq(await page.locator('#study-stage .ex-kicker').textContent(), 'Type the meaning', where + ': the exercise says what it asks');
    eq(await page.locator('#study-stage .ex-prompt .seg-colour').textContent(), 'گربه', where + ': the asked word in colour');
    const f = page.locator('#study-stage .ex-typed-input');
    eq(await f.evaluate(i => [i.lang, i.dir, getComputedStyle(i).direction]), ['en', 'ltr', 'ltr'],
       where + ': the field is English, left to right, though the sentence\'s language is Persian');
    const li = page.locator('#study-stage .footnotes li');
    eq([await li.count(), await li.evaluate(e => [getComputedStyle(e).listStyleType, getComputedStyle(e).textAlign])],
       [1, ['none', 'start']], where + ': the one Note, unnumbered and flush to the start');
    if (where !== 'computer') {
      // a finger's field, half the line wide (17); the footnote's mark a finger's target too
      const fb = await rect(page, '#study-stage .ex-typed-input'), lb = await rect(page, '#study-stage .ex-fill-typed');
      assert(fb.h >= 47.5 && fb.w >= lb.w / 2 - 1, where + ': the field is 48 px high and half the line wide: ' + JSON.stringify([fb, lb.w]));
      const mk = await rect(page, '#study-stage .fnref');
      assert(mk.h >= 43.5 && mk.w >= 43.5, where + ': the footnote\'s mark is a finger\'s target: ' + JSON.stringify(mk));
      // the bar (7): ⓘ and + Add a word one row of two equal cells, over Skip and Check -- shown though the field has
      // the focus, for no keyboard came with it
      const info = await rect(page, '#btn-origin'), add = await rect(page, '.dk-answerbar [data-wd-add]');
      eq(await page.locator('.dk-answerbar [data-wd-add]').textContent(), '+ Add a word', where + ': + Add a word says what it adds');
      assert(Math.abs(info.y - add.y) < 1 && Math.abs(info.w - add.w) < 1.5 && add.w >= 150,
             where + ': ⓘ and + Add a word share a row in two equal cells: ' + JSON.stringify([info, add]));
      const chk = await rect(page, '#btn-check');
      assert(chk.y > info.y + info.h - 1, where + ': Check is under them, at the foot');
      // a line said with no sheet open stands above the bar (9)
      await page.locator('#btn-check').tap();
      await toast(page, /^Type your answer first\.$/);
      eq(await under(page, '.wd-toast'), [], where + ': "Type your answer first." covers no button of the bar');
      // the Working pill stands above it too (9)
      await page.evaluate(() => { window.__u1 = ParsehActivity.local('Building the practice pack'); });
      await page.locator('#parseh-activity .pa-pill').waitFor({state: 'visible'});
      eq(await under(page, '#parseh-activity .pa-pill'), [], where + ': the Working pill covers no button of the bar');
      await page.evaluate(() => window.__u1.end(true));
      // THE KEYBOARD UP (17): the page left 360 px high with the field focused; ⓘ and + Add a word fold away, Check stays
      await f.focus();
      await page.setViewportSize({width: 390, height: 360});
      await until(() => page.locator('#btn-origin').isHidden(), 'the top row folded', {ms: 4000});
      assert(await page.locator('.dk-answerbar [data-wd-add]').isHidden() && await page.locator('#btn-check').isVisible(),
             where + ': with the keyboard up, ⓘ and + Add a word fold away and Check stays');
      await page.setViewportSize({width: 390, height: 844});
      await f.blur();
      await until(() => page.locator('#btn-origin').isVisible(), 'the top row back', {ms: 4000});
      // a wrong answer: "I was right" a whole row of its own, padded, and Next where Check was (7)
      await f.fill('xyz.');
      const before = await rect(page, '#btn-check');
      await page.locator('#btn-check').tap();
      await verdict(page, /^Not quite\./);
      const ov = await rect(page, '#btn-override'), bar = await rect(page, '.dk-answerbar'), nx = await rect(page, '#btn-next');
      assert(ov.w >= bar.w - 40 && await page.locator('#btn-override').evaluate(b => { const g = document.createRange(); g.selectNodeContents(b); const t = g.getBoundingClientRect(), o = b.getBoundingClientRect(); return t.left - o.left >= 12 && o.right - t.right >= 12; }),
             where + ': "I was right" is a whole row, its text clear of its edges: ' + JSON.stringify([ov.w, bar.w]));
      assert(Math.abs(nx.x - before.x) < 1 && Math.abs(nx.y - before.y) < 1 && Math.abs(nx.w - before.w) < 1,
             where + ': Next is where Check was: ' + JSON.stringify([before, nx]));
      eq(await sideways(page), 0, where + ': nothing sideways');
      await shot(page, 'm1-meaning-' + where);
      // the title is never cut at 390 px (17): long counts go to a line of their own
      await page.evaluate(() => { document.querySelector('#study-counts').textContent = '12 reviews · 3 learning · 4 added by you · 10 new'; });
      eq(await page.locator('#study-name').evaluate(t => t.scrollWidth <= t.clientWidth), true, where + ': the title is not cut');
      eq(await sideways(page), 0, where + ': and nothing goes sideways');
    }
    await page.close();
    if (ctx) await ctx.close();
  }
  await Deno.remove(sched('fa-en', 'گربه'));

  // m2) THE PERSIAN BLANK IN ITS SENTENCE (11), no Latin letter in it (10): the sentence opens with the missing word,
  //     so the blank stands at the right end of the right-to-left line, on that line -- where the transliteration under
  //     it puts its gap first
  await api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {direction: 'production', typed: false}});
  r = await drawn('fa-en', 'سگ', x => x.form === 1 && /^text: \[\[\[w\]\]/m.test(x.markdown), 0, learning);
  for (const where of ['computer', 'mobile']) {
    const ctx = where === 'computer' ? null : await ctxOf('phone', 'fa');
    const page = await studyFirst(ctx || desk, '/words/fa-en/study', 'U1 blank ' + where);
    eq([(await cur(page)).unit, (await cur(page)).form], ['سگ', 1], where + ': the Persian bank cloze');
    eq(await page.locator('#study-stage .ex-kicker').textContent(), 'Choose the missing word', where + ': it says what it asks');
    // the sentence's FIRST line (a long one wraps at 390 px): the blank is on it, right of its words
    const blank = await rect(page, '#study-stage .ex-blank');
    const run = await page.locator('#study-stage .ex-fill [data-tl-kind]').first().evaluate(e => {
      const b = e.getClientRects()[0]; return {x: b.x, y: b.y, w: b.width, h: b.height}; });
    assert(blank.y < run.y + run.h && run.y < blank.y + blank.h, where + ': the blank is on the sentence\'s first line: ' + JSON.stringify([blank, run]));
    assert(blank.x >= run.x + run.w - 2, where + ': at its right end, where a Persian sentence starts: ' + JSON.stringify([blank, run]));
    assert(/^___ /.test(await page.locator('#study-stage .ex-said.ex-card-transliteration').textContent()),
           where + ': as the transliteration puts the gap first');
    eq(await page.locator('#study-stage .ex-blank').evaluate(b => getComputedStyle(b, '::after').content), 'none',
       where + ': the one blank shows no slot letter');
    await shot(page, 'm2-persian-blank-' + where);
    await page.close();
    if (ctx) await ctx.close();
  }
  await api('/words/api/settings', {code: 'fa', gloss: 'en', changes: {typed: true}});

  // m3) THE ⓘ SHEET ON A PHONE (8, 9, 17): three buttons that say what they do, one under the other; what the toggle
  //     did is said in the sheet, over no button; the pictogram's credit in plain words, its licence once
  r = await drawn('it-en', 'cane', x => !!(x.origin && x.origin.pictogram), 0, learning);
  for (const where of ['mobile', 'app']) {
    const ctx = where === 'app' ? await appPhone('it') : await ctxOf('phone', 'it');
    const st = await studyFirst(ctx, '/words/it-en/study', 'U1 sheet ' + where);
    eq((await cur(st)).unit, 'cane', where + ': cane, with its pictogram');
    // what a press of the toggle came to, for a wait of it that ends red (a0.8.8: once "and back" did, and its log could
    // not say whether the press was never sent or never answered)
    const sent = [];
    st.on('request', q => { if (/\/words\/api\/form1$/.test(q.url())) sent.push({q, at: Date.now(), after: null}); });
    st.on('response', a => { const x = sent.find(y => y.q === a.request()); if (x) x.after = Date.now() - x.at; });
    const turned = (label, what) => until(() => st.locator('.wd-sheet [data-wd-form1]').textContent().then(t => t === label), what, {ms: 5000,
      show: async () => 'the presses sent: ' + JSON.stringify(sent.map(x => ({body: x.q.postData(), ago: Date.now() - x.at, answered: x.after}))) + '; the page: ' +
        JSON.stringify(await st.evaluate(() => [...document.querySelectorAll('.wd-sheet [data-wd-form1], .wd-toast:not([hidden])')].map(e => e.textContent + (e.disabled ? ' (greyed)' : ''))))});
    await st.locator('#btn-origin').tap();
    await st.waitForSelector('.wd-sheet');
    eq(await st.locator('.wd-sheet-acts .wd-btn').allTextContents(), ['Bad sentence', 'Let me choose this word, not type it', 'Copy into a deck…'],
       where + ': the sheet\'s three buttons say what they do');
    const acts = await st.locator('.wd-sheet-acts .wd-btn').evaluateAll(bs => bs.map(b => { const r = b.getBoundingClientRect(); return [r.x, r.y, r.width]; }));
    const sw = (await rect(st, '.wd-sheet')).w;
    assert(acts.every(a => a[2] >= sw - 40) && acts[1][1] > acts[0][1] && acts[2][1] > acts[1][1],
           where + ': one under the other, the whole width: ' + JSON.stringify(acts));
    const text = await st.locator('.wd-sheet-body').innerText();
    assert(/The pictogram is by Sergio Palao, from ARASAAC/.test(text) && !/Pictograms author|License/.test(text),
           where + ': the pictogram\'s credit in plain words: ' + text.replace(/\s+/g, ' '));
    eq((text.match(/CC BY-NC-SA/g) || []).length, 1, where + ': its licence said once');
    await st.locator('.wd-sheet [data-wd-form1]').tap();
    await turned('Ask me to type this word again', 'the toggle turned');
    await toast(st, /^From its next exercise on, you choose this word from four\.$/);
    eq(await st.evaluate(() => !!document.querySelector('.wd-sheet .wd-toast')), true, where + ': what it did is said in the sheet');
    eq(await under(st, '.wd-toast'), [], where + ': over none of its buttons');
    await shot(st, 'm3-sheet-' + where);
    // in the dark theme the sheet is dark too, its buttons with it (the study page is the studio's: its colours have
    // other names than the Words pages')
    await st.evaluate(() => document.body.setAttribute('data-theme', 'dark'));
    eq(await st.evaluate(() => [getComputedStyle(document.querySelector('.wd-sheet')).backgroundColor,
                                getComputedStyle(document.querySelector('.wd-sheet-acts .wd-btn')).backgroundColor,
                                getComputedStyle(document.querySelector('.wd-sheet-acts .wd-btn')).color]),
       ['rgb(33, 26, 29)', 'rgb(33, 26, 29)', 'rgb(230, 218, 222)'], where + ': in the dark theme the sheet and its buttons are dark, their words light');
    await shot(st, 'm3-sheet-dark-' + where);
    // a line of a fault, in the dark theme: dark words on the light red, as the reader's toast (a0.8.5's review)
    const bad = await st.evaluate(() => { document.documentElement.setAttribute('data-theme', 'dark'); const t = document.createElement('div'); t.className = 'wd-toast wd-bad'; document.body.appendChild(t);
      const s = getComputedStyle(t), r = [s.color, s.backgroundColor]; t.remove(); document.documentElement.removeAttribute('data-theme'); return r; });
    eq(bad, ['rgb(23, 18, 20)', 'rgb(231, 155, 132)'], where + ': a fault\'s line in the dark theme is dark on light red');
    await st.evaluate(() => document.body.removeAttribute('data-theme'));
    await st.locator('.wd-sheet [data-wd-form1]').tap();
    await turned('Let me choose this word, not type it', 'and back');
    await st.locator('.wd-sheet .wd-x').tap();
    await ctx.close();
  }

  // m4) THE RIGHT CHOICE ONE MISSED (17): tagged "correct answer" after a space -- no bullet, which at a phone's size
  //     reads as the option's own full stop ("bank.")
  const dir0 = (await api('/words/api/state?code=it&gloss=en')).json.settings.direction;
  await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {direction: 'comprehension'}});
  r = await drawn('it-en', 'cane', x => x.form === 5);
  {
    const ctx = await ctxOf('phone', 'it');
    const st = await studyFirst(ctx, '/words/it-en/study', 'U1 missed');
    const c4 = await cur(st);
    eq([c4.unit, c4.form], ['cane', 5], 'the meaning of cane in its sentence, chosen from four');
    await st.locator('#btn-check').tap();
    await verdict(st, /^Not quite\./);
    eq(await st.locator('#study-stage .ex-option.answer-missed').evaluate(o => getComputedStyle(o, '::after').content),
       '"correct answer"', 'the right choice is tagged "correct answer", with no bullet');
    await shot(st, 'm4-missed-phone');
    await ctx.close();
  }
  await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {direction: dir0}});
}

/* ====== h) the hub's count is the door's ====== */
console.log('h) the hub\'s count');
{
  const due = (await api('/words/api/state?code=it&gloss=en')).json.counts.due;
  const page = await open(desk, '/', 'hub again');
  await page.waitForSelector('.hub-browser template[data-hub-count="nwdue"][data-filled]', {state: 'attached'});
  eq(await page.locator('.hub-browser a.door[href="/words/"] .tag').textContent(), due + ' due', `the Words door says what the pair says is due (${due})`);
  assert(due >= 1, 'and something is due: the words studied are learning');
  await page.close();
}

/* ====== j) no pack between computers, and a corpus fetched again (lane K) ====== */
console.log('j) a computer asks no other computer for a pack; a corpus fetched again');
{
  // a0.8.0, workstream 6: a pack is assembled on a computer, and goes from a computer to a device only (tests/
  // app_words_pack.mjs drives that); a computer with no sentences gets them and builds, and asks no other computer
  const page = await open(desk, '/words/de-en/', 'de pair, no sentences');
  await page.waitForSelector('[data-pack-state="missing"]');
  eq(await page.locator('[data-wd-ask], [data-wd-refetch], [data-wd-get]').count(), 0, 'no "Build it on another computer", no fetch from one');
  eq(await page.locator('[data-get-corpus]').count(), 1, 'Get the sentences here… is what it offers');
  await page.goto(B + '/words/fa-en/');
  await page.waitForSelector('[data-pack-state]');
  eq(await page.locator('[data-wd-refetch], [data-wd-ask], [data-wd-get]').count(), 0, 'a pack built here, no partner: nothing to fetch from another computer');
  // THE TEXT AND THE BUTTON AGREE (the UI review's finding 14): the Persian pack is behind and its sentences are not
  // here; building it again needs them, and the one button says it gets them and builds, with its size
  const behind = await page.locator('[data-pack-state="behind"]').textContent();
  assert(/Building it again needs the sentences, which are not on this computer: the button below gets them, and the pack is built again from them\./.test(behind) &&
         !/build it again to bring it up to date/.test(behind), 'the Persian card says building needs the sentences first: ' + behind);
  const fb = await page.locator('[data-get-corpus]').textContent();
  assert(/^Get the sentences and build · \d+ MB…$/.test(fb) && await page.locator('[data-get-corpus][data-and-build]').count() === 1,
         'and its one button says so, with the size: ' + fb);
  eq(await page.locator('[data-wd-build]').count(), 0, 'no Build button that could not build');
  await page.close();
}
{
  // A REBUILT CORPUS REBUILDS THE PACK: the reading help's own route, then the pack's build as a task of its own
  const page = await open(desk, '/words/it-en/', 'it pair, rebuilt');
  await page.waitForSelector('[data-levels] li');
  const r = await api('/lookup/api/getcorpus', {code: 'it', gloss: 'en'});
  eq(r.status, 200, 'the Italian sentences fetched again (the reading help\'s Rebuild)');
  await until(async () => { const b = (await api('/words/api/build?code=it&gloss=en')).json.build; return b && b.state === 'running'; }, 'the pack\'s build after the corpus', {ms: 15000});
  assert(true, 'once the corpus is fetched, the pack\'s build follows as a task');
  await page.reload();
  await until(() => page.locator('[data-wd-build-line] span').textContent().then(t => /Reading the sentences/.test(t)).catch(() => false), 'the build\'s line', {ms: 8000});
  assert(true, 'the pair\'s page draws its progress');
  const act = JSON.stringify((await api('/__activity')).json || {});
  assert(/practice pack/.test(act), 'and it is on the activity list, as every long work is: ' + act.slice(0, 300));
  await until(async () => (await api('/words/api/state?code=it&gloss=en')).json.pack.state === 'current', 'the pack current', {ms: 20000});
  await page.waitForSelector('[data-pack-state="current"]', {timeout: 20000}).catch(async e => {
    throw Error('FAIL: the page after the rebuild: ' + await page.locator('[data-status]').textContent() + ' / ' +
                JSON.stringify((await api('/words/api/state?code=it&gloss=en')).json.pack));
  });
  // "Ready, built <day>" (finding 14): the day readable and on one line, or where it was built when the pack has no day
  const ready = await page.locator('[data-pack-state="current"]').textContent();
  const dayEl = page.locator('[data-pack-state="current"] [data-day]');
  if (await dayEl.count()) {
    assert(/^\d{1,2} [A-Z][a-z]{2} \d{4}$/.test(await dayEl.textContent()) &&
           await dayEl.evaluate(e => getComputedStyle(e).whiteSpace) === 'nowrap', 'its day readable, on one line: ' + await dayEl.textContent());
  }
  assert(/^Ready, built (\d{1,2} [A-Z][a-z]{2} \d{4}|on this computer)\./.test(ready) && !/made/.test(ready.split('.')[0]),
         'ready, built (a day, or here): ' + ready.slice(0, 60));
  assert(/^Ready, built/.test(await page.locator('[data-pack-state="current"]').textContent()) &&
         await page.locator('[data-levels] li').count() > 0, 'the page draws the pack current again, nothing pressed, its levels there');
  // C8: the basic-concept check of the pack -- a builder's check, so not on the pack's card but inside "Where the
  // levels come from", closed, in plain words (the owner's decision 4), opened by a click
  const core = (await api('/words/api/state?code=it&gloss=en')).json.pack.core;
  eq(await page.locator('[data-status] [data-core]').count(), 0, 'the pack\'s card says nothing of the basic-concept check');
  eq(await page.locator('[data-wd-sources] [data-core]').count(), 1, 'it is in "Where the levels come from"');
  eq(await page.locator('[data-core]').evaluate(d => d.open), false, 'closed at first');
  // the card it is in is folded too (a0.8.5, the UI review D3): opened first, as a person would
  if (!(await page.locator('details[data-wd-sources]').evaluate(d => d.open))) await page.locator('details[data-wd-sources] > summary').click();
  await page.locator('[data-core] summary').click();
  const coreText = (await page.locator('[data-core]').textContent()).replace(/\s+/g, ' ');
  assert(core && core.concepts === 207 && coreText.includes(core.covered + ' of the 207 everyday meanings of a basic list') &&
         coreText.includes('have a word in levels 1 to 2.') &&
         await page.locator('[data-core] li').count() === core.missing.length && /Swadesh/.test(coreText) &&
         core.moved === 40 && coreText.includes('40 words were moved up to level 2 from deeper levels') &&
         coreText.includes('1 more is taught as a word card') && !/Basic concepts|1 more are/.test(coreText),
         'in plain words, which everyday meanings levels 1-2 have no word for: ' + coreText.slice(0, 200));
  await page.close();
}

/* ====== k) the dictionary ====== */
console.log('k) the dictionary: fetched again, fetched first, refused');
const dictHas = async (code) => JSON.parse((await run(PY, ['-c', `import sqlite3,os,json;p=os.path.join(${JSON.stringify(TMP)},"dict","${code}.db")
if not os.path.isfile(p): print("null")
else:
  c=sqlite3.connect(p);t={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
  print(json.dumps({"examples": c.execute("SELECT COUNT(*) FROM example").fetchone()[0] if "example" in t else None,
                    "built": (c.execute("SELECT value FROM meta WHERE key='built'").fetchone() or [""])[0]}))`])).out);
{
  // FETCH THE DICTIONARY AGAIN: the card says why and the size; the sheet says it again with the room; the job is followed
  const page = await open(desk, '/words/it-en/', 'it dictionary again');
  eq(await dictHas('it'), {examples: null, built: '2026-11-20'}, 'the Italian dictionary here has no examples (made before a0.8.0)');
  const get = page.locator('[data-wd-dict-get]');
  // in "Where the levels come from", folded (a0.8.5, the UI review D3): its heading names the offer; opened by a click
  await page.waitForSelector('details[data-wd-sources]');
  assert(/ · (Fetch the dictionary again|.+ and \d+ more)/.test(await page.locator('details[data-wd-sources] > summary').textContent()),
         'the folded card\'s heading says what it offers: ' + await page.locator('details[data-wd-sources] > summary').textContent());
  await page.locator('details[data-wd-sources] > summary').click();
  await get.waitFor();
  const label = await get.textContent();
  assert(/^Fetch the dictionary again · \d[\d.]* (MB|GB)…$/.test(label), 'the card offers it with its size first: ' + label);
  assert(/fetched before Parseh kept Wiktionary’s examples/.test(await page.locator('[data-wd-dict]').textContent()), 'and says why');
  await get.click();
  await page.waitForSelector('.wd-sheet [data-dl]');
  assert(label.includes(await page.locator('.wd-sheet [data-dl]').textContent()), 'the sheet says the same size before anything is fetched');
  assert(/This computer has .* free\./.test(await page.locator('.wd-sheet [data-room]').textContent()), 'and the room left');
  await shot(page, 'k1-dict-again-sheet');
  // one of the page's questions how far it is gets no answer (a0.8.8): asked again, never the end of the watch
  let asks = 0;
  await page.route('**/lookup/api/dicts', r => ++asks === 2 ? r.abort('connectionreset') : r.continue());
  await page.locator('.wd-sheet [data-wd-dict-go]').click();
  await until(() => page.locator('[data-wd-dict-line]').textContent().then(t => t.trim().length > 0).catch(() => false), 'the job\'s line', {ms: 8000});
  assert(true, 'pressed: the job\'s line is drawn while it runs: ' + await page.locator('[data-wd-dict-line]').textContent().catch(() => ''));
  await page.waitForSelector('[data-wd-dict-get]', {state: 'detached', timeout: 30000});
  assert(asks > 2, 'with one question how far it is lost on the way: asked again (' + asks + ')');
  const after = await dictHas('it');
  assert(after && after.examples === 1, 'the job ran: the dictionary here now keeps its example (' + JSON.stringify(after) + ')');
  await page.waitForSelector('[data-pack-state="behind"]', {timeout: 10000});
  assert(/dictionary was fetched again/.test(await page.locator('[data-status]').textContent()),
         'the card changed by itself: no offer, and the pack is behind the new dictionary');
  await page.close();
  lostOnPurpose('it dictionary again', 1);
}
{
  // A THIN PAIR GETS ITS DICTIONARY FIRST: said, with the size on the button, before it is pressed
  const page = await open(desk, '/words/ca-en/', 'ca thin build');
  await page.waitForSelector('[data-wd-build-dict]');
  assert(/no dictionary for Catalan .* so the build first gets the dictionary \(about \d+ MB to download/.test(
    await page.locator('[data-wd-build-dict]').textContent()), 'Catalan: the card says the build gets the dictionary first, and its size');
  const bl = await page.locator('[data-wd-build]').textContent();
  assert(/^Build the practice pack · \d+ MB$/.test(bl), 'the button carries the size: ' + bl);
  eq(await dictHas('ca'), null, 'no Catalan dictionary before');
  await shot(page, 'k2-thin-build');
  await page.locator('[data-wd-build]').click();
  await until(() => page.locator('[data-wd-build-line] span').textContent().then(t => /Getting the dictionary for Catalan/.test(t)).catch(() => false), 'the dictionary\'s line', {ms: 10000});
  assert(true, 'pressed: the build\'s line says it is getting the dictionary first');
  await page.waitForSelector('[data-levels] li', {timeout: 30000});
  const ca = await dictHas('ca');
  assert(ca && ca.examples === 1, 'the dictionary came from the stand-in before the pack: ' + JSON.stringify(ca));
  assert(/The dictionary for Catalan came with it/.test(await page.locator('[data-wd-build-note]').textContent()),
         'and the page says it came with the pack');
  eq(await page.locator('[data-wd-build-dict]').count(), 0, 'nothing more to get: the offer is gone');
  await page.close();
}
{
  // NO NETWORK: kaikki's stand-in never answers Turkish's request; the pack is built without it and says why
  const page = await open(desk, '/words/tr-en/', 'tr no network');
  await page.waitForSelector('[data-wd-build-dict]');
  await page.locator('[data-wd-build]').click();
  await page.waitForSelector('[data-levels] li', {timeout: 60000});
  // EACH MISSING THING ONCE, WITH ITS REASON (the UI review's finding 14): the line of what the next build gets first
  // says why the last one could not; the build's own note does not say it again
  const dictLine = await page.locator('[data-wd-build-dict]').textContent();
  assert(/^The last build could not get the dictionary for Turkish \(no network answered\), so its words are not grouped and glossed by it\. The next build tries again/.test(dictLine) &&
         await page.locator('[data-wd-build-dict][data-wd-missed]').count() === 1,
         'Turkish without a network: the pack is built, and the dictionary\'s line says why it has none: ' + dictLine);
  const card = (await page.locator('[data-status]').textContent()).replace(/\s+/g, ' ');
  eq([(card.match(/could not get the dictionary/g) || []).length, (card.match(/could not be fetched|Build it again once online/g) || []).length],
     [1, 0], 'and says it once: no second line of the same reason on the card');
  if (await page.locator('[data-wd-build-freq]').count())
    eq((card.match(/could not get the frequency list/g) || []).length, 1, 'the frequency list\'s reason, once too');
  eq(await dictHas('tr'), null, 'and nothing half-made is left as a dictionary');
  assert(await page.locator('[data-wd-build-dict]').count() === 1, 'the offer stays for the next build');
  await shot(page, 'k3-no-network');
  await page.close();
}
await desk.close();
} catch (e) { failure = e; }

console.log('i) nothing went wrong');
if (browser) await browser.close();
// its end awaited, not slept on: the log is whole (a traceback printed on the way out is read below) and the
// server's atexit has removed its copies of the fixture templates (words_fixture.py) before the tree goes
try { await srv.stop(); } catch (e) { failed(String(e.message || e)); }
try {
  eq(errors, [], 'no page threw or logged an error');
  const said = srv.log();
  assert(!/Traceback/.test(said), 'the server printed no traceback' + (/Traceback/.test(said) ? ': ' + said.slice(said.indexOf('Traceback'), said.indexOf('Traceback') + 600) : ''));
  eq((await run(PY, ['-c', OWN])).out, configBefore, 'the checkout\'s config/ is as it was');
} catch (e) { failed(String(e.message || e)); }
if (failure) failed(String(failure.stack || failure));
await Deno.remove(TMP, {recursive: true}).catch(() => {});
done();
