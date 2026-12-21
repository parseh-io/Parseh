// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_sets.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// a0.8.4, SETS OF YOUR OWN, DRIVEN on the REAL hub (tests/words_list_harness.py's tree: the Italian pack grown by 420
// words, 340 met, 10 counted as known by the placement test), with a mouse at 1280x800 and a finger at 390x844:
//
//  a) THE PAIR'S PAGE: "Your sets" says there is none; "New set…" makes "Colours"; a second "colours" is refused in the
//     sheet; the card lists the set with its counts and Study, See its words, Rename…, Delete…
//  b) A WORD'S PAGE: "Add to a set…" puts the word in Colours; the page names the set, one a line, with "Remove"
//  c) YOUR WORDS: a row's "Add to a set…" puts a word in; "See its words" opens the list filtered by the set, its words
//     "not studied yet · sets: Colours"; the Topic filter names the set "(your set)"
//  d) A WORD OF ONE'S OWN typed with its meaning (the door's own set-put, the one Add a word's chooser calls) waits in
//     the set, not in the ordinary session
//  e) STUDYING THE SET: its new words come in the order put in, to the end of the set; outside it, the first exercise
//     of the ordinary session is not one of them
//  f) RENAME and DELETE from the pair's page: deleting keeps every schedule
//  g) THE PHONE: the card, the word page's sheet from the foot, the filter sheet naming the set, a finger's height
//  i) NOTHING WENT WRONG: no page error, no traceback, the checkout's config/ as it was
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-words-sets-'});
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
const built = await run(PY, ['tests/words_list_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
const log = [];
const PORT = freePort();
const hub = new Deno.Command(PY, {args: ['tests/words_list_harness.py', 'serve', TMP, String(PORT)], cwd: root, stdout: 'piped', stderr: 'piped'}).spawn();
drain(hub.stdout, log); drain(hub.stderr, log);
const B = `http://127.0.0.1:${PORT}`;
for (const t = Date.now();;) {
  try { const r = await fetch(B + '/__activity'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
  if (Date.now() - t > 90000) throw Error('the hub did not start:\n' + log.join(''));
  await sleep(250);
}
const KNOWN = [/\/mt\/(en-en|engine)\/meta\.json/, /Failed to load resource: the server responded with a status of 404/];
// the second "colours" is refused on purpose (a): the browser logs the door's 400 as a failed resource
let REFUSED = 0;
const errors = [];
function watch(page, label) {
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => {
    if (m.type() !== 'error' || KNOWN.some(k => k.test(m.text()))) return;
    if (REFUSED > 0 && /status of 400/.test(m.text())) { REFUSED--; return; }
    errors.push(`${label}: console: ${m.text()}`);
  });
}
async function shot(page, name, full = false) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: full});
}
async function until(f, ms = 10000, what = '') {
  const t = Date.now();
  for (;;) { const v = await f(); if (v) return v; if (Date.now() - t > ms) throw Error('FAIL: timed out waiting for ' + what); await sleep(100); }
}
let browser, failure;
async function ctxOf(kind) {
  const phone = kind === 'phone';
  const opts = phone ? {viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: ANDROID}
    : {viewport: {width: 1280, height: 800}};
  const ctx = await browser.newContext(opts);
  await ctx.addCookies([{name: 'parseh_mode', value: phone ? 'mobile' : 'browser', url: B}]);
  await ctx.addInitScript(m => { try { localStorage.setItem('parseh_mode', m); } catch (e) {} }, phone ? 'mobile' : 'browser');
  return ctx;
}
async function open(ctx, path, label) {
  const page = await ctx.newPage();
  watch(page, label || path);
  await page.goto(B + path);
  return page;
}
const api = async (path, body) => {
  const r = await fetch(B + path, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {});
  return await r.json();
};
const P = 'code=it&gloss=en';
const toast = (page, re) => until(() => page.locator('.wd-toast').textContent().then(t => re.test(t)).catch(() => false), 8000, 'the line ' + re);
const cur = page => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current());
const seqOf = page => page.evaluate(() => window.ParsehWords && ParsehWords.study ? ParsehWords.study.seq() : 0);
// ANY EXERCISE ANSWERED as a person who does not know the word would: "Show answer" where the exercise has it; else a
// guess typed or the first choice taken, then Check; then Next (the study page's own buttons, as words_door.mjs drives)
async function answerAny(page, how) {
  const vis = sel => page.locator(sel).first().isVisible().catch(() => false);
  const press = sel => how === 'tap' ? page.locator(sel).first().tap() : page.locator(sel).first().click();
  if (await vis('#btn-show')) await press('#btn-show');
  else {
    if (await vis('#study-stage input[type=text], #study-stage textarea')) await page.locator('#study-stage input[type=text], #study-stage textarea').first().fill('xyz');
    else if (await vis('#study-stage .ex-choice, #study-stage button.ex-opt, #study-stage [data-choice]')) await press('#study-stage .ex-choice, #study-stage button.ex-opt, #study-stage [data-choice]');
    if (await vis('#btn-check')) await press('#btn-check');
  }
  try { await page.locator('#btn-next').waitFor({state: 'visible', timeout: 8000}); }
  catch (_) {
    throw Error('FAIL: an exercise this suite cannot answer: ' + JSON.stringify(await page.evaluate(() => ({
      r: window.ParsehWords.study.current(), buttons: [...document.querySelectorAll('#study-stage button, .dk-answerbar button')]
        .filter(b => b.getClientRects().length).map(b => b.id || b.className + ':' + b.textContent.trim().slice(0, 20))}))));
  }
  await press('#btn-next');
}
async function settled(page) {
  await page.waitForFunction(() => !document.querySelector('#wl-root[aria-busy]') && document.querySelector('[data-wl-said]') &&
    document.querySelector('[data-wl-said]').textContent !== 'Loading…');
  await sleep(50);
}
const rowsShown = page => page.$$eval('[data-wl-row]', rs => rs.map(r => r.getAttribute('data-wl-row')));
const schedules = async () => {
  const out = {};
  for await (const e of Deno.readDir(`${TMP}/words/it-en/schedule`)) out[e.name] = await Deno.readTextFile(`${TMP}/words/it-en/schedule/${e.name}`);
  return out;
};

// the words to put in: five the placement test counted as known (none studied), put in against their order
const known = (await api(`/words/api/list?${P}&stage=known&order=alpha&limit=50`)).rows;
assert(known.length >= 4, 'the tree has words counted as known to put in a set: ' + known.length);
const byRank = [...known].sort((a, b) => b.rank - a.rank);           // rarest first: the curriculum's order reversed
const [W1, W2, W3, W4] = byRank.map(r => r.key);
const head = k => known.find(r => r.key === k).head;
let SID = '';

async function computer() {
  const ctx = await ctxOf('computer');
  console.log('a) the pair\'s page: Your sets');
  let page = await open(ctx, '/words/it-en/', 'pair computer');
  await page.waitForSelector('[data-wl-sets-card]');
  assert(/No set yet/.test(await page.textContent('[data-wl-sets-card]')), 'no set yet, said with what a set is');
  await page.click('[data-wl-set-new]');
  await page.waitForSelector('[data-wl-new-set-sheet]');
  await page.fill('[data-wl-set-new-name]', 'Colours');
  await page.click('[data-wl-set-new-go]');
  await toast(page, /The set “Colours” is made/);
  await page.waitForSelector('[data-wl-set]');
  SID = await page.getAttribute('[data-wl-set]', 'data-wl-set');
  assert(/^[0-9a-f]{8}$/.test(SID), 'the set is listed: ' + SID);
  eq(await page.locator('[data-wl-set] .wl-set-name').textContent(), 'Colours', 'by its name');
  assert(await page.locator('[data-wl-set-study]').isDisabled(), 'an empty set\'s Study is not offered yet');
  // a second one of the same name, case aside, is refused in the sheet
  await page.click('[data-wl-set-new]');
  await page.fill('[data-wl-set-new-name]', 'colours');
  REFUSED = 1;
  await page.click('[data-wl-set-new-go]');
  await until(() => page.locator('.wl-sheet-said').textContent().then(t => /already/i.test(t)).catch(() => false), 5000, 'the refusal');
  assert(true, 'a second "colours" is refused in the sheet: ' + await page.locator('.wl-sheet-said').textContent());
  await page.keyboard.press('Escape');
  eq(await page.locator('[data-wl-set]').count(), 1, 'still one set');
  // A SET'S ROW (a0.8.5 UI review, D4): its name is the link to its words, then Study, Cram… (a0.8.5, bump-and-cram)
  // and More… (Rename…, Delete…)
  eq(await page.$$eval('[data-wl-set] .wl-set-acts > *', a => a.map(x => x.textContent)), ['Study', 'Cram…', 'More…'],
    'the set offers Study, Cram… and More…');
  assert(/[?&]topic=set%3A|[?&]topic=set:/.test(await page.locator('[data-wl-set] a.wl-set-name').getAttribute('href')), 'its name is the link to its words');
  await shot(page, 'computer-pair-sets');

  console.log('b) a word\'s page: Add to a set…');
  for (const k of [W1, W2]) {
    const f = known.find(r => r.key === k).file;
    page = await open(ctx, `/words/it-en/word/${f}`, 'word ' + k);
    await page.waitForSelector('[data-wl-set-open]');
    assert(/In no set of yours/.test(await page.textContent('[data-wl-sets]')), k + ': in no set yet');
    {
      // a0.8.5's look-and-use review: "Add to a set…" has its space before the next heading ("Sentences")
      const gap = await page.evaluate(() => {
        const b = document.querySelector('[data-wl-set-open]').getBoundingClientRect();
        const h = [...document.querySelectorAll('h2')].find(x => x.getBoundingClientRect().top > b.top);
        return h ? Math.round(h.getBoundingClientRect().top - b.bottom) : null;
      });
      assert(gap === null || gap >= 12, k + ': "Add to a set…" stands apart from the next heading (' + gap + ' px)');
    }
    await page.click('[data-wl-set-open]');
    await page.waitForSelector('[data-wl-set-sheet]');
    eq(await page.$eval('[data-wl-set-sheet] select[data-wl-set-choose]', s => [...s.options].map(o => o.textContent)), ['Colours', 'New set…'],
      k + ': the sheet offers the sets and "New set…"');
    if (k === W1) await shot(page, 'computer-word-add-to-set');
    await page.click('[data-wl-set-add]');
    await toast(page, new RegExp('is in “Colours”: it comes when you study “Colours”'));
    await page.waitForSelector('[data-wl-in-set]');
    assert(/Colours/.test(await page.textContent('[data-wl-in-set]')), k + ': the page names the set');
    eq(await page.locator('[data-wl-set-remove]').textContent(), 'Remove', k + ': with "Remove" (a0.8.5, the UI review E3)');
    if (k === W2) {
      // taken out and put back: the order put in is the order of the last putting in
      await page.click('[data-wl-set-remove]');
      await toast(page, /Taken out of “Colours”/);
      await page.waitForSelector('[data-wl-set-open]');
      eq(await page.locator('[data-wl-in-set]').count(), 0, k + ': out of the set');
      await page.click('[data-wl-set-open]');
      await page.click('[data-wl-set-add]');
      await page.waitForSelector('[data-wl-in-set]');
    }
    await page.close();
  }

  console.log('c) Your words: a row\'s Add to a set…, the list by the set');
  page = await open(ctx, '/words/it-en/list', 'list computer');
  await page.waitForSelector('[data-wl-table] [data-wl-row]');
  await settled(page);
  await page.fill('[data-wl-q]', head(W3));
  await sleep(300);
  await settled(page);
  await page.click(`[data-wl-row="${W3}"] [data-wl-row-set]`);
  await page.waitForSelector('[data-wl-set-sheet]');
  await page.click('[data-wl-set-add]');
  await toast(page, /is in “Colours”/);
  await page.close();
  // a word of one's own, typed with its meaning, from + Add a word and its chooser
  console.log('d) + Add a word: a word of your own, typed with its meaning, put in the set');
  page = await open(ctx, '/words/it-en/', 'pair computer 2');
  await page.waitForSelector('[data-wd-add-here]');
  await page.click('[data-wd-add-here]');
  await page.waitForSelector('[data-add-set] select[data-wl-set-choose]');
  eq(await page.$eval('[data-add-set] select[data-wl-set-choose]', s => [...s.options].map(o => o.textContent)), ['none', 'Colours', 'New set…'],
    'Add a word offers "Put it in a set": none, Colours, New set…');
  eq(await page.textContent('[data-add-set-says]'), 'It comes first in your next session.', 'with none: first in the next session');
  await page.selectOption('[data-add-set] select[data-wl-set-choose]', SID);
  eq(await page.textContent('[data-add-set-says]'), 'It comes when you study Colours.', 'with Colours: "It comes when you study Colours."');
  await page.fill('[data-add-q]', 'arancione');
  await page.click('[data-add-look]');
  await page.waitForSelector('.wd-cand [data-own]');
  await page.fill('.wd-cand [data-own]', 'orange');
  await shot(page, 'computer-add-a-word-set');
  await page.click('.wd-cand [data-add-go]');
  await toast(page, /Put in “Colours”: arancione comes when you study “Colours”/);
  await page.click('.wd-sheet-acts .wd-btn');                    // Done
  const waiting = (await api(`/words/api/sets?${P}&id=${SID}`)).set.words.map(w => w.key);
  assert(waiting.includes('arancione'), 'arancione (orange) is in Colours');
  const row = (await api(`/words/api/list?${P}&q=arancione&limit=5`)).rows.find(r => r.key === 'arancione');
  eq([row.kind, row.sets], ['set', ['Colours']], 'it waits in the set, not among the words added and waiting');
  // THE TOPICS CARD AND STUDY THESE: the set right after "Added by me", named as yours
  await page.reload();
  await page.waitForSelector('[data-wd-topics-card]');
  await page.click('[data-wd-tp-toggle]');
  const tops = await page.$$eval('[data-topics] li[data-topic]', ls => ls.slice(0, 2).map(l => [l.getAttribute('data-topic'), l.querySelector('.wd-rname').textContent]));
  eq(tops, [['added', 'Added by me'], ['set:' + SID, 'Colours (your set)']], 'the Topics card: the set right after "Added by me", named as yours');
  // a0.8.5 (seven points, 5): a set keeps its own order and its own Study button; "What to study" does not list it
  await page.click('[data-wd-choice-line] [data-wd-choose]');
  await page.waitForSelector('[data-wd-what] .wd-wt-row[data-topic]');
  eq(await page.locator(`[data-wd-what] .wd-wt-row[data-topic="set:${SID}"]`).count(), 0, 'a set is not among "What to study"\'s topics');
  await page.keyboard.press('Escape');
  // the fourth from the pair's page's link to the list
  await page.waitForSelector('[data-wl-set]');
  assert(/4 words · 4 not studied yet/.test(await page.textContent('[data-wl-set]')), 'the card counts 4 words, 4 not studied yet');
  await page.click('[data-wl-set-see]');
  await page.waitForURL(/\/list\?topic=set%3A/);
  await page.waitForSelector('[data-wl-row]');
  await settled(page);
  eq((await rowsShown(page)).sort(), [W1, W2, W3, 'arancione'].sort(), 'See its words: the list holds the set\'s words only');
  eq(await page.$eval('select[data-wl-topic]', s => s.options[s.selectedIndex].textContent), 'Colours (your set)', 'the Topic filter names the set as yours');
  const far = await page.$$eval('[data-wl-row] .wl-far', a => [...new Set(a.map(x => x.textContent))]);
  eq(far, ['not studied yet · sets: Colours'], 'each says "not studied yet · sets: Colours"');
  // A SET'S ROW IS A TABLE ROW: its cells side by side under their headings (a row's class is wl-<kind>, and the
  // fresh read of the pictures found wl-set clashing with the sets card's own rows, every cell stacked in Word)
  const cells = await page.$$eval('[data-wl-table] tbody tr', trs => trs.map(tr => {
    const xs = [...tr.children].map(td => Math.round(td.getBoundingClientRect().left));
    return {display: getComputedStyle(tr).display, rising: xs.every((x, i) => !i || x > xs[i - 1]),
            spill: [...tr.children].filter(td => td.scrollWidth > td.clientWidth + 1).map(td => td.textContent)};
  }));
  assert(cells.every(c => c.display === 'table-row' && c.rising), 'each set row\'s cells side by side in their columns: ' + JSON.stringify(cells[0]));
  eq(cells.flatMap(c => c.spill), [], 'and no cell spills into the next');
  await shot(page, 'computer-list-by-set');
  // the fifth from the list filtered by the set: clear the filter, search, the row's button
  await page.selectOption('select[data-wl-topic]', '');
  await settled(page);
  await page.fill('[data-wl-q]', head(W4));
  await sleep(300);
  await settled(page);
  await page.click(`[data-wl-row="${W4}"] [data-wl-row-set]`);
  await page.click('[data-wl-set-add]');
  await toast(page, /is in “Colours”/);
  await page.close();
  const order = (await api(`/words/api/sets?${P}&id=${SID}`)).set.words.map(w => w.key);
  eq(order, [W1, W2, W3, 'arancione', W4], 'the set holds the five in the order put in');

  console.log('e) studying the set');
  // outside the set: the ordinary session does not start with its words
  page = await open(ctx, '/words/it-en/study', 'study pair');
  await until(() => cur(page), 10000, 'the first exercise');
  const first = await cur(page);
  assert(![W1, W2, W3, W4, 'arancione'].includes(first.unit), 'the ordinary session does not start with the set\'s words (' + first.unit + ')');
  await page.close();
  page = await open(ctx, '/words/it-en/', 'pair computer 3');
  await page.waitForSelector('a[data-wl-set-study]');
  await page.click('[data-wl-set-study]');
  await page.waitForURL(/\/study\?topic=set%3A/);
  await until(() => cur(page), 10000, 'the set\'s first exercise');
  // the head counts the set whole, arancione (one's own, no level) too: as its card (the integration, a0.8.5)
  await until(async () => /Colours: 5 words/.test(await page.textContent('[data-wd-choice-said]').catch(() => '')), 8000,
              'the head "Studying: your set Colours: 5 words." (' + await page.textContent('[data-wd-choice-said]').catch(() => '') + ')');
  await shot(page, 'computer-study-set');
  const met = [];
  for (let i = 0; i < 40; i++) {
    const x = await cur(page);
    if (!x) break;
    if (x.kind === 'ahead') break;                       // the set's own words done: the session offers to study ahead
    if (!met.includes(x.unit.split('|')[0])) met.push(x.unit.split('|')[0]);
    const s = await seqOf(page);
    await answerAny(page, 'click');
    await until(async () => (await seqOf(page)) > s || !(await cur(page)), 8000, 'the next');
  }
  eq(met, [W1, W2, W3, 'arancione', W4], 'the set\'s words came in the order put in, every one');
  const after = (await api(`/words/api/sets?${P}`)).sets[0];
  eq([after.words, after.studied, after.waiting], [5, 5, 0], 'studied to its end: 5 of 5 studied');
  await page.close();

  console.log('f) rename and delete');
  page = await open(ctx, '/words/it-en/', 'pair computer 4');
  // Rename… and Delete… are in the set's More… sheet (a0.8.5, the UI review D4)
  await page.waitForSelector('[data-wl-set-more]');
  await page.click('[data-wl-set-more]');
  await page.click('[data-wl-set-more-sheet] [data-wl-set-rename]');
  await page.fill('[data-wl-set-rename-name]', 'Colori');
  await page.click('[data-wl-set-rename-go]');
  await toast(page, /Renamed: “Colori”/);
  await until(() => page.locator('[data-wl-set] .wl-set-name').textContent().then(t => t === 'Colori'), 5000, 'the new name');
  assert(true, 'renamed: Colori');
  const before = await schedules();
  await page.click('[data-wl-set-more]');
  await page.click('[data-wl-set-more-sheet] [data-wl-set-delete]');
  await page.waitForSelector('[data-wl-set-delete-sheet]');
  const text = await page.textContent('[data-wl-set-delete-sheet] .wd-sheet-body');
  assert(/The set “Colori” is deleted. Its 5 words stay as they are/.test(text), 'the sheet says the words stay: ' + text.trim());
  eq(await page.$$eval('[data-wl-set-delete-sheet] .wd-sheet-acts button', b => b.map(x => x.textContent)), ['Delete the set', 'Cancel'],
    'no partner: one button');
  await shot(page, 'computer-delete-set');
  await page.click('[data-wl-where]');
  await toast(page, /The set “Colori” is deleted/);
  await page.waitForSelector('.wl-sets-none');
  eq(await schedules(), before, 'every schedule as it was');
  await page.close();
  await ctx.close();
}

async function phone() {
  console.log('g) the phone');
  await api('/words/api/set-make', {code: 'it', gloss: 'en', name: 'Animals'});
  const ctx = await ctxOf('phone');
  let page = await open(ctx, '/words/it-en/', 'pair phone');
  await page.waitForSelector('[data-wl-set]');
  const fit = await page.evaluate(() => ({w: document.documentElement.scrollWidth, v: innerWidth,
    hs: [...document.querySelectorAll('[data-wl-set] .wd-btn')].map(b => Math.round(b.getBoundingClientRect().height))}));
  assert(fit.w <= fit.v, 'nothing sideways: ' + JSON.stringify(fit));
  assert(fit.hs.every(h => h >= 40), 'the set\'s buttons a finger\'s height: ' + fit.hs);
  await shot(page, 'phone-pair-sets');
  const f = known.find(r => r.key === W1).file;
  page = await open(ctx, `/words/it-en/word/${f}`, 'word phone');
  await page.waitForSelector('[data-wl-set-open]');
  await page.locator('[data-wl-set-open]').tap();
  await page.waitForSelector('[data-wl-set-sheet]');
  const g = await page.evaluate(() => { const r = document.querySelector('[data-wl-set-sheet] .wd-sheet').getBoundingClientRect(); return {bottom: Math.round(r.bottom), h: innerHeight}; });
  assert(Math.abs(g.bottom - g.h) <= 2, 'the sheet comes from the foot: ' + JSON.stringify(g));
  await shot(page, 'phone-word-add-to-set');
  await page.locator('[data-wl-set-add]').tap();
  await toast(page, /is in “Animals”/);
  page = await open(ctx, '/words/it-en/list', 'list phone');
  await page.waitForSelector('ul.wl-rows [data-wl-row]');
  await page.locator('[data-wl-filter-open]').tap();
  await page.waitForSelector('[data-wl-filter-sheet]');
  const opts = await page.$eval('[data-wl-filter-sheet] select[data-wl-topic]', s => [...s.options].map(o => o.textContent));
  assert(opts.includes('Animals (your set)'), 'the filter sheet names the set as yours: ' + opts.slice(0, 4));
  const sid2 = (await api(`/words/api/sets?${P}`)).sets[0].id;
  await page.selectOption('[data-wl-filter-sheet] select[data-wl-topic]', 'set:' + sid2);
  await page.keyboard.press('Escape');
  await settled(page);
  eq(await rowsShown(page), [W1], 'the list by the set on the phone');
  assert(/sets: Animals/.test(await page.textContent(`[data-wl-row="${W1}"]`)), 'and its row says it is in Animals: ' +
    (await page.textContent(`[data-wl-row="${W1}"]`)).replace(/\s+/g, ' '));
  await shot(page, 'phone-list-by-set');
  await ctx.close();
}

try {
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), args: ['--no-sandbox']});
  await computer();
  await phone();
  console.log('i) nothing went wrong');
  eq(errors, [], 'no page error');
  assert(!/Traceback/.test(log.join('')), 'no traceback from the hub');
  eq((await run(PY, ['-c', OWN])).out, configBefore, 'the checkout\'s config/ as it was');
} catch (e) {
  failure = e;
} finally {
  try { await browser?.close(); } catch (_) {}
  try { hub.kill('SIGTERM'); await hub.status; } catch (_) {}
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
if (failure) {
  console.log(failure.message);
  if (errors.length) console.log(errors.join('\n'));
  const tb = log.join('').split('\n').filter(l => /Traceback|Error/.test(l)).slice(0, 10);
  if (tb.length) console.log(tb.join('\n'));
  console.log(`\n${passed} passed, then FAILED`);
  Deno.exit(1);
}
console.log(`\n${passed} passed`);
