// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_dicts.mjs
//      WORDS_SHOTS=<dir> saves the screenshots; WORDS_THEME=dark draws the pages dark
//
// "IN THE DICTIONARY" ON THE PAGES (a0.8.5, TODOs/PROMPT-a0.8.5-words-meanings.md H; docs/words.md "The dictionary's
// entries on the pages"), DRIVEN on the REAL hub (tests/words_after_harness.py's packs, the dictionary's entries added
// as the builder writes them by tests/words_dicts_fixture.py; English-Persian left without them, as a pack built
// before a0.8.5), a mouse at 1280x800 and a finger at 390x844:
//
//  a) THE DOOR: cane's five entries, "dog" marked "this card's meaning", the fourth and fifth behind "2 more
//     entries", source and licence; banca asked for "bank": "bench" "also taught · a unit of its own", the dated
//     entry's stale line; gatto's "cat" "Not in the dictionary"; a pack built before: nothing, no error
//  b) EVERY TYPE OF EXERCISE (bank cloze, typed cloze, build the sentence, full sentence, meaning choice, gloss card,
//     recall card): before the answer no block and no request for it; after the answer -- wrong, right, or the
//     self-rated card's Show -- the block by itself, the card's line marked, placed after the answer bar with Next in
//     reach; the next exercise starts without it
//  c) THE CLOUD: before the answer the asked word opens closed, no entries; after it the tapped word's cloud holds its
//     entries, the card's line marked
//  d) THE WORD'S PAGE: "In the dictionary" in place of the bare Senses, each taught line with its sentences and "a
//     unit of its own"; a pack built before keeps its Senses
//  e) A PACK BUILT BEFORE a0.8.5: the study page and the cloud with no block and no error
//  f) nothing went wrong: no page error, the checkout's config/ as it was
//  i)  nothing went wrong: no page error, the checkout's config/ as it was
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-wdicts-'});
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
const THEME = Deno.env.get('WORDS_THEME') || '';

const configBefore = (await run(PY, ['-c', OWN])).out;
const built = await run(PY, ['tests/words_after_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
for (const [pair, all] of [['it-en', false], ['fa-en', true], ['en-it', true], ['ja-en', true]]) {
  const f = await run(PY, ['tests/words_dicts_fixture.py', `${TMP}/corpus/${pair}.words.db`].concat(all ? ['--all'] : []));
  if (f.code) throw Error('the entries could not be added:\n' + f.err);
}
const log = [];
const PORT = freePort();
const hub = new Deno.Command(PY, {args: ['tests/words_after_harness.py', 'serve', TMP, String(PORT)], cwd: root,
                                  stdout: 'piped', stderr: 'piped'}).spawn();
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
  page.asked = [];
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
  page.on('response', r => { if (r.status() >= 400 && r.status() !== 404) errors.push(`${label}: ${r.status()} ${r.request().method()} ${r.url()}`); });
  page.on('request', r => { if (/\/words\/api\/entries/.test(r.url())) page.asked.push(r.url().replace(B, '')); });
}
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}${THEME ? '-' + THEME : ''}.png`, fullPage: true});
}
async function api(path, body) {
  const r = await fetch(B + path, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {});
  return {status: r.status, json: await r.json().catch(() => null)};
}
async function until(f, ms = 10000, what = '') {
  const t = Date.now();
  for (;;) { const v = await f(); if (v) return v; if (Date.now() - t > ms) throw Error('FAIL: timed out waiting for ' + what); await sleep(100); }
}
const cur = page => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
const old = '2026-01-10T09:00:00+00:00';
const SCHED = {
  mature: (head, k) => ({head, trans: '', level: 1, rank: 40, introduced: old,
    state: {state: 'review', due: '2026-01-11T09:00:00+00:00', step: 0, interval: 40, ease: 2.5, reps: 6, lapses: 0, last_review: old},
    history: Array.from({length: k}, () => ({at: old, rating: 'good', result: 'right', before: 'review', form: 2, ref: '', trans: ''}))}),
  learning: (head, k) => ({head, trans: '', level: 1, rank: 40, introduced: old,
    state: {state: 'learning', due: '2026-01-11T09:00:00+00:00', step: 1, interval: 0, ease: 2.5, reps: 1, lapses: 0, last_review: old},
    history: Array.from({length: k + 1}, () => ({at: old, rating: 'good', result: 'right', before: 'new', form: 1, ref: '', trans: ''}))}),
};
SCHED.kept = (head, k) => Object.assign(SCHED.mature(head, k), {form1: {on: true, at: old}});
const schedPath = (pair, key) => `${TMP}/words/${pair}/schedule/${encodeURIComponent(key)}.json`;
async function fresh(pair) { try { await Deno.remove(`${TMP}/words/${pair}/schedule`, {recursive: true}); } catch (_) {} }
async function drawn(pair, key, want, make) {
  const [code, gloss] = pair.split('-');
  await fresh(pair);
  await Deno.mkdir(`${TMP}/words/${pair}/schedule`, {recursive: true});
  const got = new Set();
  for (let k = 0; k < 80; k++) {
    await Deno.writeTextFile(schedPath(pair, key), JSON.stringify(make(key, k)));
    const r = (await api('/words/api/next', {code, gloss, filter: {}})).json;
    if (r) got.add(`${r.unit} form ${r.form}`);
    if (r && String(r.unit || '').split('|')[0] === key && want(r)) return r;
  }
  throw Error(`FAIL: ${pair} ${key}: the wanted exercise was never drawn (drawn: ${[...got].join('; ')})`);
}

const bin = Deno.env.get('CHROME_BIN');
let browser, failure;
async function ctxOf(kind) {
  const phone = kind === 'phone';
  const ctx = await browser.newContext(phone ? {viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true,
                                                hasTouch: true, userAgent: ANDROID} : {viewport: {width: 1280, height: 800}});
  await ctx.addCookies([{name: 'parseh_mode', value: phone ? 'mobile' : 'browser', url: B}]);
  await ctx.addInitScript(([m, t]) => { try { localStorage.setItem('parseh_mode', m); if (t) localStorage.setItem('parseh_theme', t); } catch (e) {} },
                          [phone ? 'mobile' : 'browser', THEME]);
  return ctx;
}
async function study(ctx, pair, label) {
  const page = await ctx.newPage();
  watch(page, label);
  await page.goto(`${B}/words/${pair}/study`);
  await until(() => cur(page), 10000, 'the first exercise of ' + label);
  await page.waitForSelector('#study-stage .exercise, #study-stage [data-wd-sentence], #study-stage *', {timeout: 10000});
  return page;
}
const press = (page, loc, phone) => phone ? loc.tap() : loc.click();
const vis = (page, sel) => page.locator(sel).first().isVisible().catch(() => false);
// an answer of each type: wrong unless `how` is 'right' (the meaning choice, the bank); the self-rated card's Show
async function answer(page, r, how, phone) {
  if (await vis(page, '#btn-show')) { await press(page, page.locator('#btn-show'), phone); return 'shown'; }
  if (r.form === 5) await press(page, page.locator(`#study-stage .ex-option[data-correct="${how === 'right' ? 1 : 0}"]`).first(), phone);
  else if (r.form === 1) {
    const items = page.locator('#study-stage .ex-bank .ex-item, #study-stage .ex-bank button');
    const words = await items.allTextContents();
    const want = r.sentence_view.text.slice(r.sentence_view.marks[0][0], r.sentence_view.marks[0][0] + r.sentence_view.marks[0][1]);
    await press(page, items.nth(Math.max(0, words.findIndex(w => (how === 'right') === (w.trim() === want)))), phone);
  } else if (await vis(page, '#study-stage textarea, #study-stage input[type=text]'))
    await page.locator('#study-stage textarea, #study-stage input[type=text]').first().fill('zzz');
  await press(page, page.locator('#btn-check'), phone);
  await until(async () => (await page.locator('#study-result').textContent().catch(() => '')).trim() || await vis(page, '#rating-bar'),
              8000, 'the answer');
  return 'checked';
}
const block = page => page.locator('#study [data-wd-dicts-after] [data-wd-dicts], [data-wd-dicts-after] [data-wd-dicts]');
const html = async (path) => { const r = await fetch(B + path); return await r.json(); };
const textOf = s => s.replace(/<[^>]+>/g, '').replace(/&rsquo;/g, '’').replace(/&#x27;|&#39;/g, "'").replace(/&middot;/g, '·').replace(/&ldquo;|&rdquo;/g, '"');

try {
  /* ---------------- a) the door ---------------- */
  console.log('a)  the door');
  {
    let d = await html('/words/api/entries?code=it&gloss=en&key=cane&card=dog');
    eq(d.has, true, 'cane: entries');
    const t = textOf(d.html);
    assert(/^In the dictionary/.test(t), 'headed "In the dictionary": ' + t.slice(0, 40));
    assert(/dog this card’s meaning/.test(t), 'dog marked "this card\'s meaning"');
    eq((d.html.match(/data-wd-dent=/g) || []).length, 5, 'its five entries, whole');
    assert(/<summary>2 more entries<\/summary>/.test(d.html), 'the fourth and fifth behind "2 more entries"');
    eq(d.html.indexOf('data-wd-dent="201"') < d.html.indexOf('data-wd-dent="202"'), true, 'the card\'s entry first');
    assert(/Wiktionary, extracted by kaikki\.org \(wiktextract\) · CC BY-SA 4\.0/.test(t), 'source and licence');
    assert(/\(figuratively, derogatory\)/.test(t), 'a line\'s tags said');
    d = await html('/words/api/entries?code=it&gloss=en&key=banca&card=bank');
    const b = textOf(d.html);
    assert(/bank \(financial institution\) this card’s meaning/.test(b), 'banca asked for "bank": its line marked');
    assert(/bench, seat also taught · a unit of its own/.test(b), '"bench": also taught, a unit of its own');
    assert(/class="wd-dl wd-dl-stale"><span class="wd-dl-tags">\(dated\)/.test(d.html), 'the dated entry\'s line stale');
    assert(!/more entries/.test(d.html), 'two entries: nothing folded');
    d = await html('/words/api/entries?code=it&gloss=en&key=banca&card=bench');
    assert(/bench, seat this card’s meaning/.test(textOf(d.html)) && /bank \(financial institution\) also taught · a unit of its own/.test(textOf(d.html)),
           'asked for "bench": the marks the other way');
    d = await html('/words/api/entries?code=it&gloss=en&key=gatto&card=cat');
    assert(/Not in the dictionary: this card’s meaning, "cat", comes from \d+ translated sentences?\./.test(textOf(d.html)),
           'gatto: "cat" not in the dictionary: ' + textOf(d.html).slice(0, 140));
    assert(/tomcat/.test(d.html) && !/data-wd-dl=/.test(d.html), 'and its entry whole, no line marked');
    d = await html('/words/api/entries?code=it&gloss=en&key=cane');
    assert(/dog taught/.test(textOf(d.html)) && !/this card/.test(d.html), 'no card: "taught"');
    d = await html('/words/api/entries?code=it&gloss=en&key=cane&asked=1');
    assert(/dog this card’s meaning/.test(textOf(d.html)), 'a card of the word whole (a gloss card): its unit\'s line marked');
    d = await html('/words/api/entries?code=it&gloss=en&key=uva&asked=1');
    assert(/Grapes this card’s meaning/.test(textOf(d.html)) && !/raisin this/.test(textOf(d.html)),
           'a word taught by its gloss alone: the line that reads as its gloss marked: ' + textOf(d.html).slice(0, 120));
    d = await html('/words/api/entries?code=it&gloss=en&key=pane&card=bread');
    eq([d.ok, d.has, d.html], [true, false, ''], 'a word with no entries: nothing');
    d = await html('/words/api/entries?code=en&gloss=fa&key=dog&card=dog');
    eq([d.ok, d.has, d.html], [true, false, ''], 'a pack built before a0.8.5 (no table): nothing, no error');
    // the look door: before the answer (the asked word closed) no entries; after it, with the card
    let l = (await api('/words/api/look', {code: 'it', gloss: 'en', text: 'cane', closed: 'cane'})).json;
    eq([l.state, l.entries_html], ['closed', undefined], 'the look door before the answer: closed, no entries');
    l = (await api('/words/api/look', {code: 'it', gloss: 'en', text: 'cane', key: 'cane', closed: '', card: {key: 'cane', trans: 'dog'}})).json;
    assert(/dog this card’s meaning/.test(textOf(l.entries_html || '')), 'after it: the entries, the card\'s line marked');
    // SAID ONCE (a0.8.5's look-and-use review): "dog", cane's one meaning, is a line of the entry shown -- the
    // dictionary's block alone; gatto's "cat" is not in the dictionary -- both stay
    eq(l.entries_said, true, 'cane: every meaning of the pack\'s entry is in the dictionary\'s entry: said once');
    {
      const g = (await api('/words/api/look', {code: 'it', gloss: 'en', text: 'gatto', key: 'gatto', closed: '', card: {key: 'gatto', trans: 'cat'}})).json;
      eq([!!g.entries_html, !!g.entries_said], [true, false], 'gatto: a meaning the dictionary lacks: both stay');
    }
    l = (await api('/words/api/look', {code: 'it', gloss: 'en', text: 'cane', key: 'cane', closed: '', card: {key: 'gatto', trans: 'cat'}})).json;
    assert(/dog taught/.test(textOf(l.entries_html || '')), 'another card\'s word: "taught", nothing of the card');
    l = (await api('/words/api/look', {code: 'en', gloss: 'fa', text: 'dog', key: 'dog', closed: ''})).json;
    eq([l.ok, l.entries_html], [true, undefined], 'the look door on a pack built before: as before');
  }

  browser = await chromium.launch({executablePath: bin, headless: true});
  const desk = await ctxOf('desk');
  const phone = await ctxOf('phone');

  /* ---------------- b) every type of exercise ---------------- */
  console.log('b)  every type of exercise');
  const CASES = [
    ['it-en', 'cane', 5, {direction: 'comprehension'}, 'mature', 'wrong', 'dog', 'computer'],
    ['it-en', 'banca', 5, {direction: 'comprehension'}, 'mature', 'right', 'bank (financial institution)', 'phone'],
    ['it-en', 'cane', 1, {direction: 'production'}, 'kept', 'wrong', 'dog', 'computer'],
    ['it-en', 'gatto', 2, {direction: 'production'}, 'learning', 'wrong', '', 'phone'],
    ['it-en', 'cane', 4, {direction: 'production'}, 'mature', 'wrong', 'dog', 'computer'],
    ['ja-en', '犬', 3, {direction: 'production', build_sentence: true, typed: false}, 'mature', 'wrong', 'dog', 'computer'],
    ['fa-en', 'نان', 6, {direction: 'comprehension'}, 'learning', 'shown', 'bread', 'phone'],
    ['en-it', 'run', 9, {practice: 'recall'}, 'mature', 'shown', '', 'computer'],
  ];
  const seen = new Set();
  for (const [pair, key, form, settings, sch, how, line, where] of CASES) {
    const [code, gloss] = pair.split('-');
    if (Object.keys(settings).length) await api('/words/api/settings', {code, gloss, changes: settings});
    // the unit the case is about: banca is two units, banca|bank and banca|bench, and a0.8.5's draw may give either
    // first; the case is "bank"'s card
    const UNIT = {banca: 'banca|bank'};
    const r = await drawn(pair, key, x => x.form === form && (!UNIT[key] || String(x.unit) === UNIT[key]), SCHED[sch]);
    const isPhone = where === 'phone', label = `${pair} ${key} form ${form} (${where})`;
    const page = await study(isPhone ? phone : desk, pair, label);
    const c = await cur(page);
    eq([String(c.unit).split('|')[0], c.form], [key, form], `${label}: drawn`);
    await sleep(400);
    eq([await page.locator('[data-wd-dicts]').count(), page.asked.length], [0, 0], `${label}: before the answer, no block and no request for it`);
    const did = await answer(page, c, how, isPhone);
    await until(() => block(page).count(), 8000, label + ': the block after the answer');
    eq(await page.locator('[data-wd-dicts-after]').count(), 1, `${label}: after the answer (${did}), the block, once`);
    if (line) eq(await page.locator('[data-wd-dicts-after] [data-wd-dl="this"] .wd-dl-t').allTextContents(), [line],
                 `${label}: the card's line marked (${decodeURIComponent(page.asked.join(' '))})`);
    const order = await page.evaluate(() => {
      const a = document.querySelector('.dk-answerbar'), d = document.querySelector('[data-wd-dicts-after]');
      return !!(a && d && (a.compareDocumentPosition(d) & Node.DOCUMENT_POSITION_FOLLOWING));
    });
    eq(order, true, `${label}: after the answer bar`);
    if (!isPhone) {
      // the block below the answer's buttons: it never moves Next (or the grades) from where the answer put them
      const [bar, blk] = await page.evaluate(() => ['.dk-answerbar', '[data-wd-dicts-after]']
        .map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [Math.round(r.top), Math.round(r.bottom)]; }));
      assert(blk[0] >= bar[1], `${label}: on the computer the block starts under the answer's buttons (${blk[0]} >= ${bar[1]})`);
    }
    await shot(page, `dicts-b-${pair}-${form}-${where}`);
    seen.add(form);
    // on to the next exercise: the block goes with the card
    const seq0 = await page.evaluate(() => ParsehWords.study.seq());
    if (await vis(page, '#rating-bar [data-rating="again"]')) {
      await press(page, page.locator('#rating-bar [data-rating="again"]'), isPhone);
      await until(() => vis(page, '#btn-next'), 8000, label + ': Next after the grade');
    }
    await press(page, page.locator('#btn-next'), isPhone);
    await until(async () => (await page.evaluate(() => ParsehWords.study.seq())) !== seq0 || await vis(page, '#study-done'), 8000,
                label + ': the next (' + JSON.stringify(await page.evaluate(() => [...document.querySelectorAll('#study-actions button, #rating-bar button')].filter(b => b.offsetParent).map(b => b.textContent))) + ')');
    await sleep(500);
    eq(await page.locator('[data-wd-dicts-after]').count(), 0, `${label}: the next exercise starts without it`);
    await page.close();
  }
  eq([...seen].sort(), [1, 2, 3, 4, 5, 6, 9], 'every type of exercise with a sentence or a card: 1 2 3 4 5 6 9');

  /* ---------------- c) the cloud ---------------- */
  console.log('c)  the cloud');
  for (const [where, ctx] of [['computer', desk], ['phone', phone]]) {
    const isPhone = where === 'phone';
    await api('/words/api/settings', {code: 'it', gloss: 'en', changes: {direction: 'comprehension'}});
    await drawn('it-en', 'cane', x => x.form === 5 && /\bcane\b/.test(x.sentence_view.text), SCHED.mature);
    const page = await study(ctx, 'it-en', 'cloud ' + where);
    const asked = page.locator('#study-stage [data-wd-sentence] [data-wd-asked], #study-stage [data-wd-sentence] .wd-asked').first();
    await press(page, asked, isPhone);
    await until(() => page.locator('[data-wd-cloud]').count(), 5000, 'the cloud before');
    eq([await page.locator('[data-wd-cloud-closed]').count(), await page.locator('[data-wd-cloud] [data-wd-dicts]').count()], [1, 0],
       `${where}: before the answer the asked word opens closed, no entries`);
    await page.keyboard.press('Escape').catch(() => {});
    await answer(page, await cur(page), 'wrong', isPhone);
    await until(() => block(page).count(), 8000, 'the block');
    await press(page, page.locator('#study-stage [data-wd-sentence] [data-wd-asked], #study-stage [data-wd-sentence] .wd-asked').first(), isPhone);
    await until(() => page.locator('[data-wd-cloud] [data-wd-dicts]').count(), 5000, 'the cloud\'s entries');
    eq(await page.locator('[data-wd-cloud] [data-wd-dl="this"] .wd-dl-t').textContent(), 'dog', `${where}: after it, the cloud holds the entries, "dog" marked`);
    eq(await page.locator('[data-wd-cloud] [data-wd-dicts-more] summary').textContent(), '4 more entries',
       `${where}: in the cloud the card's entry alone open, the other four one press away`);
    eq(await page.locator('[data-wd-cloud] [data-wd-entry]').count(), 0,
       `${where}: "dog" said once: the dictionary's block alone, no short entry above it saying "dog" again`);
    const cl = await page.locator('[data-wd-cloud]').boundingBox();
    const vh = isPhone ? 844 : 800;
    assert(cl.height <= vh * 0.75, `${where}: the cloud the size of a cloud (${Math.round(cl.height)} of ${vh} px)`);
    await shot(page, `dicts-c-cloud-${where}`);
    await page.close();
  }

  /* ---------------- d) the word's page ---------------- */
  console.log('d)  the word\'s page');
  {
    const page = await desk.newPage();
    watch(page, 'word page');
    await page.goto(`${B}/words/it-en/word/banca`);
    await page.waitForSelector('[data-wd-dicts]');
    eq(await page.locator('.wd-dicts-page h2').textContent(), 'In the dictionary', 'banca\'s page: "In the dictionary"');
    eq(await page.locator('h2', {hasText: /^Senses$/}).count(), 0, 'in place of the bare Senses');
    const bank = (await page.locator('[data-wd-dl="taught"]').allTextContents()).map(x => x.replace(/\s+/g, ' '));
    eq(bank.length, 2, 'its two taught lines: ' + JSON.stringify(bank));
    assert(bank.every(x => /a unit of its own · \d+ sentences?$/.test(x)), 'each: a unit of its own and its sentences');
    await shot(page, 'dicts-d-word-page');
    await page.goto(`${B}/words/en-fa/word/dog`);
    await page.waitForSelector('.wd-main h1, .wd-head-word');
    eq([await page.locator('[data-wd-dicts]').count(), await page.locator('h2', {hasText: /^Senses$/}).count()], [0, 1],
       'a pack built before: its Senses, no block');
    await page.close();
  }

  /* ---------------- d2) Add a word: one press away ---------------- */
  console.log('d2) Add a word: the found word\'s entries one press away');
  {
    const page = await desk.newPage();
    watch(page, 'add a word');
    await page.goto(`${B}/words/it-en/`);
    await page.locator('[data-wd-add-here], [data-wd-add]').first().click();
    await page.locator('[data-add-q]').fill('banca');
    await page.locator('[data-add-look]').click();
    await page.waitForSelector('.wd-cand');
    const fold = page.locator('.wd-cand [data-wd-dicts-fold]');
    eq([await fold.count(), await fold.first().evaluate(d => d.open), page.asked.length], [1, false, 0],
       'banca found: "In the dictionary" folded, nothing asked yet');
    await fold.locator('summary').click();
    await until(() => fold.locator('[data-wd-dicts]').count(), 5000, 'the entries');
    eq((await fold.locator('[data-wd-dl="taught"] .wd-dl-t').allTextContents()), ['bank (financial institution)', 'bench, seat'],
       'one press: its entries, both taught lines marked');
    await shot(page, 'dicts-d2-add-a-word');
    await page.locator('[data-add-q]').fill('pane');
    await page.locator('[data-add-look]').click();
    await until(async () => (await page.locator('.wd-cand b').first().textContent()) === 'pane', 5000, 'pane found');
    eq(await page.locator('.wd-cand [data-wd-dicts-fold]').count(), 0, 'a word the pack keeps no entries for: no fold');
    await page.goto(`${B}/words/en-fa/`);
    await page.locator('[data-wd-add-here], [data-wd-add]').first().click();
    await page.locator('[data-add-q]').fill('dog');
    await page.locator('[data-add-look]').click();
    await page.waitForSelector('.wd-cand');
    eq(await page.locator('.wd-cand [data-wd-dicts-fold]').count(), 0, 'a pack built before a0.8.5: no fold');
    await page.close();
  }

  /* ---------------- e) a pack built before a0.8.5 ---------------- */
  console.log('e)  a pack built before');
  {
    await api('/words/api/settings', {code: 'en', gloss: 'fa', changes: {direction: 'comprehension'}});
    await drawn('en-fa', 'dog', x => x.form === 5, SCHED.mature);
    const page = await study(desk, 'en-fa', 'older pack');
    await answer(page, await cur(page), 'wrong', false);
    await sleep(1200);
    eq([page.asked.length, await page.locator('[data-wd-dicts]').count()], [1, 0], 'asked once after the answer; nothing to show');
    const w = page.locator('#study-stage [data-wd-sentence] .wd-w').first();
    if (await w.count()) {
      await w.click();
      await until(() => page.locator('[data-wd-cloud]').count(), 5000, 'the cloud');
      eq(await page.locator('[data-wd-cloud] [data-wd-dicts]').count(), 0, 'the cloud as before');
    }
    await page.close();
  }

  /* ---------------- f) nothing went wrong ---------------- */
  console.log('f)  nothing went wrong');
  eq(errors, [], 'no page error, no failed request');
  assert(!/Traceback/.test(log.join('')), 'no traceback in the hub\'s log');
  eq((await run(PY, ['-c', OWN])).out, configBefore, 'the checkout\'s config/ as it was');
} catch (e) {
  failure = e;
} finally {
  if (browser) await browser.close();
  try { hub.kill('SIGTERM'); await hub.status; } catch (_) {}
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
if (failure) { console.error(String(failure.stack || failure)); console.error("page errors: " + JSON.stringify(errors)); console.error(log.join('').slice(-3000)); Deno.exit(1); }
console.log(`\nwords_dicts: ${passed} passed`);
