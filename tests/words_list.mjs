// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_list.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// a0.8.4, YOUR WORDS, DRIVEN on the REAL hub (tests/words_list_harness.py: the Italian pack grown by 420 words, 340
// of them met -- schedules made by a script in every stage, 17 added and waiting, 10 known from the placement test --
// and three Persian words studied), with a mouse at 1280x800, a narrow window at 600, and a finger at 390x844:
//
//  a) THE COMPUTER'S TABLE: the counts said; 50 rows and "Show more"; "/" puts the focus in the search; a search
//     without the accent or the case finds the words (the server folds); Escape empties it; the columns sort (aria-sort
//     said); the filters in the bar (stage, topic); Tab from the search reaches the filters and then the first row's
//     link, which names the word, its meaning, how far and when it comes back
//  b) FORGET A WORD from its row: the sheet says what goes and for how long it can be brought back (no partner: one
//     button); the row goes; "Forgotten recently" lists it; "Bring it back" puts it back; "Study it" on a word the
//     placement test counted as known makes it a word added and waiting
//  c) A NARROW WINDOW on the computer: the rows, the filters behind their button
//  d) THE PHONE: two-line rows, nothing sideways, rows and controls a finger's height; the search bar stays at the top
//     while the list scrolls; more rows come at the foot by themselves; the filters in a sheet that Escape closes;
//     a Persian word set right of its row
//  e) A WORD'S PAGE: "Forget this word" (the sheet, then "Not studied yet."); a known word offers "Study it"
//  f) THE PAIR'S PAGE: "Your words (N)" opens the list; "Reset this pair…" in the pair's settings (lib/words.js,
//     opening window.ParsehWordList.resetSheet) says it in numbers, asks a second press, resets; the pair's page
//     then offers "Bring back N words", which brings them back
//  g) ABOVE THE APP'S GESTURE BAR: a phone and a tablet, upright and sideways, in the app (--app-inset-bottom, as
//     lib/appbridge.js sets it; and the browser's own safe-area inset where this Chromium can be told one): every sheet
//     the door draws from the foot -- the filters, a word's Forget and Add to a set…, New set…, Reset this pair…, the
//     pair's and the study page's Add a word, the study page's ⓘ -- has every button and field shown at or above the
//     screen's foot less the inset (rc1: Cancel and Done under Android's gesture bar in all four forms), and a sheet
//     taller than the screen still fits, its body scrolling with room to do it
//  h) "FORGET ALL WORDS…" ON YOUR WORDS (a0.8.5): the pair's reset with a second door.  On a computer at the end of
//     the search-and-filters row, on a phone at the foot of the list; with a filter on, the sheet's numbers are the
//     whole pair's and it says it is the reset of the pair's settings; after the second press the list holds only
//     the words added by hand, waiting; Your words offers "Bring back N words", which restores them; a pair with no
//     word draws no button
//  j) ONE ROW PER UNIT (a0.8.5, the meanings brief H): banca studied in two units of meaning (bank, bench) is two
//     rows, each its own meaning, stage and day, each opening the word's page; Study again on one moves that unit
//     alone; on the computer and the phone
//  i) NOTHING WENT WRONG: no page error, no traceback, the checkout's config/ as it was
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-words-list-'});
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
const made = JSON.parse(built.out.trim().split('\n').pop())['it-en'];
// a pair with a pack and no word at all (h): the Italian pack copied as Italian-French
await Deno.copyFile(`${TMP}/corpus/it-en.words.db`, `${TMP}/corpus/it-fr.words.db`);
const ALL = made.learning + made.young + made.mature + made.added + made.known;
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
const errors = [];
function watch(page, label) {
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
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
    : {viewport: kind === 'narrow' ? {width: 600, height: 900} : {width: 1280, height: 800}};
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
const rowsShown = page => page.$$eval('[data-wl-row]', rs => rs.map(r => r.getAttribute('data-wl-row')));
const said = page => page.textContent('[data-wl-said]');
async function settled(page) {
  await page.waitForFunction(() => !document.querySelector('#wl-root[aria-busy]') && document.querySelector('[data-wl-said]').textContent !== 'Loading…');
  await sleep(50);
}
async function search(page, text) {
  await page.fill('[data-wl-q]', text);
  await sleep(250);
  await settled(page);
}
const api = async (path, body) => {
  const r = await fetch(B + path, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {});
  return await r.json();
};

async function computer() {
  console.log('a) the computer\'s table');
  const ctx = await ctxOf('computer');
  const page = await open(ctx, '/words/it-en/list', 'list computer');
  await page.waitForSelector('[data-wl-table] [data-wl-row]');
  await settled(page);
  eq(await page.getAttribute('#wl-root', 'data-wl-layout'), 'table', 'a computer gets the table');
  eq(await said(page), `${ALL} words: ${made.learning + made.young + made.mature} studied, ${made.added} added and waiting, ${made.known} known from the placement test.`,
    'the counts are said, of every kind');
  eq((await rowsShown(page)).length, 50, 'fifty rows at first');
  assert(/Show more \(\d+ left\)/.test(await page.textContent('[data-wl-more]')), 'and "Show more" with how many are left');
  const heads = await page.$$eval('[data-wl-table] th', ths => ths.map(t => t.textContent));
  eq(heads, ['Word', 'Meaning', 'How far', 'Comes back', 'Last answer', 'Actions'], 'the columns (no Sound column: Italian has no sound line)');
  const first = await page.$$eval('[data-wl-table] tbody tr', trs => trs.slice(0, 3).map(t => t.children[2].textContent));
  eq(first, ['added, waiting', 'added, waiting', 'added, waiting'], 'by when it comes back: the words added and waiting first');
  await shot(page, 'computer-table');
  // a0.8.4 look: a row's buttons (Forget… and Add to a set…) stay inside the table, and nothing goes sideways, wide
  // and in a window just wide enough for the table (they spilled 70 px past it, and a 700 px window scrolled sideways)
  for (const w of [1280, 700]) {
    await page.setViewportSize({width: w, height: 800});
    await sleep(300);
    const m = await page.evaluate(() => { const t = document.querySelector('[data-wl-table]').getBoundingClientRect();
      const ends = [...document.querySelectorAll('[data-wl-table] tbody tr')].slice(0, 10).map(tr => Math.round(tr.lastElementChild.lastElementChild.getBoundingClientRect().right));
      // and no cell's words run into the next one's ("next sessionnot yet")
      const over = [...document.querySelectorAll('[data-wl-table] th, [data-wl-table] tbody tr:nth-child(-n+10) td')]
        .filter(c => c.scrollWidth > c.clientWidth + 1).map(c => c.textContent.trim().slice(0, 20));
      return {layout: document.querySelector('#wl-root').dataset.wlLayout, table: Math.round(t.right), ends: Math.max(...ends), side: document.scrollingElement.scrollWidth - innerWidth, over}; });
    assert(m.layout === 'table' && m.ends <= m.table && m.side === 0 && !m.over.length, w + ' px: a row\'s buttons end inside the table, no cell spills into the next, nothing sideways: ' + JSON.stringify(m));
  }
  await page.setViewportSize({width: 1280, height: 800});
  // "/" puts the focus in the search
  await page.click('h1');
  await page.keyboard.press('/');
  eq(await page.evaluate(() => document.activeElement.getAttribute('data-wl-q')), '', '"/" puts the focus in the search bar');
  await page.keyboard.type('PARÒLA01');
  await sleep(300);
  await settled(page);
  const found = await rowsShown(page);
  eq(found.length, (await api('/words/api/list?code=it&gloss=en&q=parola01&limit=200')).total, 'without the accent or the case: the same words as "parola01"');
  assert(found.length > 0 && found.every(k => k.startsWith('parola01')), `the words found are parola01… (${found.length})`);
  assert(/words?(, \d+ meanings?)? found, of \d+/.test(await said(page)), 'the line says how many were found, of how many');
  // THE MEANINGS BESIDE THE WORDS (a0.8.5's look-and-use review): the line says both counts where they differ
  {
    const all = (await api('/words/api/list?code=it&gloss=en&limit=1')).counts;
    await search(page, '');
    const line = await said(page);
    const want = all.meanings !== all.all ? `${all.all.toLocaleString('en')} words, ${all.meanings.toLocaleString('en')} meanings: `
                                          : `${all.all.toLocaleString('en')} words: `;
    assert(typeof all.meanings === 'number' && line.startsWith(want), `the whole list's line: "${want}…" (${line})`);
    await search(page, 'PARÒLA01');
  }
  await search(page, 'meaning 123');
  eq(await rowsShown(page), ['parola123'], 'a meaning in the gloss language finds its word');
  await page.focus('[data-wl-q]');
  await page.keyboard.press('Escape');
  await sleep(250); await settled(page);
  eq((await rowsShown(page)).length, 50, 'Escape empties the search');
  // the columns sort
  await page.click('[data-wl-sort=alpha]');
  await settled(page);
  const alpha = await page.$$eval('[data-wl-table] tbody .wl-word a', as => as.map(a => a.textContent));
  eq(alpha, [...alpha].sort((a, b) => a.localeCompare(b)), 'Word sorts the rows alphabetically');
  eq(await page.getAttribute('th:has([data-wl-sort=alpha])', 'aria-sort'), 'ascending', 'and says so (aria-sort)');
  eq(await page.inputValue('select[data-wl-order]'), 'alpha', 'the order\'s select follows');
  await page.click('[data-wl-sort=last]');
  await settled(page);
  const lasts = await page.$$eval('[data-wl-table] tbody tr', trs => trs.slice(0, 2).map(t => t.children[4].textContent));
  assert(lasts.every(t => /today|yesterday|ago|[0-9]/.test(t)), 'Last answer sorts the newest answers first: ' + lasts.join(', '));
  await page.click('[data-wl-sort=due]');
  await settled(page);
  // the filters
  await page.selectOption('select[data-wl-stage]', 'mature');
  await settled(page);
  const far = await page.$$eval('[data-wl-table] tbody tr', trs => trs.map(t => t.children[2].textContent));
  assert(far.length > 0 && far.every(t => t.startsWith('mature')), `How far: mature leaves the mature words (${far.length})`);
  assert((await said(page)).startsWith(`${made.mature} words found`), 'and says how many: ' + await said(page));
  await page.selectOption('select[data-wl-stage]', '');
  await page.selectOption('select[data-wl-topic]', 'noun.food');
  await settled(page);
  const food = await rowsShown(page);
  const allFood = (await api('/words/api/list?code=it&gloss=en&topic=noun.food&limit=200')).total;
  assert(food.length === Math.min(50, allFood) && allFood > 0, `Topic: food (${allFood})`);
  await page.selectOption('select[data-wl-topic]', '');
  await settled(page);
  // the keyboard: from the search, the filters, "Forget all words…" at the bar's end (a0.8.5), then the first row's link
  await page.focus('[data-wl-q]');
  const stops = [];
  for (let i = 0; i < 12; i++) {
    await page.keyboard.press('Tab');
    stops.push(await page.evaluate(() => { const a = document.activeElement; return a.tagName + (a.hasAttribute('data-wl-sort') ? ':sort' : '') + (a.hasAttribute('data-wl-forget-all') ? ':forget-all' : '') + (a.closest('[data-wl-row]') ? ':row' : ''); }));
    if (stops[stops.length - 1] === 'A:row') break;
  }
  assert(stops.slice(0, 4).every(s => s === 'SELECT'), 'Tab from the search: the four filters (' + stops.join(' ') + ')');
  assert(stops[4] === 'BUTTON:forget-all', 'then "Forget all words…", at the end of the bar (' + stops.slice(4).join(' ') + ')');
  assert(stops.includes('A:row') && stops.slice(5, stops.indexOf('A:row')).every(s => s.endsWith(':sort')), 'then the sortable headers, then the first row\'s link (' + stops.slice(5).join(' ') + ')');
  const label = await page.getAttribute('[data-wl-table] tbody tr:nth-child(1) a', 'aria-label');
  assert(/, comes back next session/.test(label), 'a screen reader names the row, how far and when it comes back: ' + label);
  await ctx.close();
}

async function forgetting() {
  console.log('b) forget a word from its row, bring it back; study a known word');
  const ctx = await ctxOf('computer');
  const page = await open(ctx, '/words/it-en/list', 'forget computer');
  await page.waitForSelector('[data-wl-row]');
  await settled(page);
  await search(page, 'parola100');
  eq(await rowsShown(page), ['parola100'], 'the word is found');
  await page.click('[data-wl-row-forget=parola100]');
  await page.waitForSelector('[data-wl-forget-sheet]');
  const text = await page.textContent('[data-wl-forget-sheet] .wd-sheet-body');
  assert(/becomes new again: its (answer|\d+ answers) and its schedule go\./.test(text), 'the sheet says what goes: ' + text.slice(0, 80));
  assert(/bring it back on this device for 30 days/.test(text), 'and that it can be brought back, for how long');
  eq(await page.$$eval('[data-wl-forget-sheet] .wd-sheet-acts button', bs => bs.map(b => b.textContent)), ['Forget this word', 'Cancel'],
    'with no partner: one button, the deletion');
  await shot(page, 'computer-forget-sheet');
  await page.click('[data-wl-where=plain]');
  await page.waitForSelector('[data-wl-forget-sheet]', {state: 'detached'});
  await settled(page);
  eq(await rowsShown(page), [], 'the row is gone');
  const sched = await Deno.stat(`${TMP}/words/it-en/schedule/parola100.json`).then(() => true, () => false);
  eq(sched, false, 'its schedule is deleted');
  await page.focus('[data-wl-q]'); await page.keyboard.press('Escape'); await sleep(250); await settled(page);
  await page.waitForSelector('[data-wl-forgotten]:not([hidden]) [data-wl-forgot=parola100]');
  assert(true, '"Forgotten recently" lists it');
  assert((await said(page)).startsWith(`${ALL - 1} words`), 'the count went down by one');
  await shot(page, 'computer-forgotten', true);
  await page.click('[data-wl-forgot=parola100] [data-wl-bring-back]');
  await until(async () => (await said(page)).startsWith(`${ALL} words`), 8000, 'the word back');
  assert(await Deno.stat(`${TMP}/words/it-en/schedule/parola100.json`).then(() => true, () => false), 'Bring it back: the schedule is back');
  eq(await page.isHidden('[data-wl-forgotten]'), true, 'and "Forgotten recently" is empty again');
  // a word the placement test counted as known
  await page.selectOption('select[data-wl-stage]', 'known');
  await settled(page);
  const known = await rowsShown(page);
  eq(known.length, made.known, 'How far: known lists the words below the placement marker');
  await page.click(`[data-wl-row-study="${known[0]}"]`);
  await until(async () => !(await rowsShown(page)).includes(known[0]), 8000, 'the row to leave "known"');
  await page.selectOption('select[data-wl-stage]', '');
  await search(page, known[0]);
  eq(await page.$$eval('[data-wl-table] tbody tr', trs => trs.map(t => t.children[2].textContent)).then(x => x.slice(0, 1)), ['added, waiting'],
    '"Study it": the word is now added and waiting, first in the next session');
  await ctx.close();
}

async function narrow() {
  console.log('c) a narrow window on the computer');
  const ctx = await ctxOf('narrow');
  const page = await open(ctx, '/words/it-en/list', 'list narrow');
  await page.waitForSelector('[data-wl-row]');
  eq(await page.getAttribute('#wl-root', 'data-wl-layout'), 'rows', 'a window 600 wide gets the rows');
  assert(await page.isVisible('[data-wl-filter-open]'), 'the filters behind their button');
  await page.setViewportSize({width: 1100, height: 800});
  await until(async () => (await page.getAttribute('#wl-root', 'data-wl-layout')) === 'table', 3000, 'the table on widening');
  assert(true, 'widened, the same page turns into the table');
  await ctx.close();
}

async function phone() {
  console.log('d) the phone');
  const ctx = await ctxOf('phone');
  const page = await open(ctx, '/words/it-en/list', 'list phone');
  await page.waitForSelector('ul.wl-rows [data-wl-row]');
  await settled(page);
  eq(await page.getAttribute('#wl-root', 'data-wl-layout'), 'rows', 'the phone gets the rows');
  eq(await page.evaluate(() => document.scrollingElement.scrollWidth - innerWidth), 0, 'nothing sideways');
  const lines = await page.$eval('ul.wl-rows li:nth-child(1) .wl-row', a => [a.querySelector('.wl-one').textContent, a.querySelector('.wl-two').textContent]);
  const top = (await api('/words/api/list?code=it&gloss=en&limit=1')).rows[0];
  assert(lines[0].includes(top.head) && lines[0].includes(top.meanings[0]) && lines[1].startsWith(top.kind === 'added' ? 'added, waiting' : top.stage), 'a row is two lines: the word and its meaning; how far and when it comes back: ' + lines.join(' / '));
  const h = await page.$$eval('ul.wl-rows .wl-row', as => as.slice(0, 10).map(a => a.getBoundingClientRect().height));
  assert(h.every(x => x >= 48), 'every row a finger\'s height: ' + Math.min(...h));
  for (const sel of ['[data-wl-q]', '[data-wl-filter-open]']) {
    const r = await page.$eval(sel, e => e.getBoundingClientRect().height);
    assert(r >= 48, sel + ' a finger\'s height (' + r + ')');
  }
  await shot(page, 'phone-rows');
  // the bar stays in reach while the list scrolls; more rows come at the foot by themselves
  await page.evaluate(() => window.scrollTo(0, 2500));
  await sleep(400);
  const bar = await page.$eval('.wl-bar', b => { const r = b.getBoundingClientRect(); return [Math.round(r.top), Math.round(r.bottom)]; });
  assert(bar[0] >= 0 && bar[1] < 200, 'scrolled down, the search bar stays at the top: ' + bar);
  await shot(page, 'phone-scrolled');
  await page.evaluate(() => window.scrollTo(0, document.scrollingElement.scrollHeight));
  await until(async () => (await rowsShown(page)).length > 50, 8000, 'more rows at the foot');
  assert(true, 'scrolled to the foot, the next rows come by themselves');
  // the filters in a sheet
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.tap('[data-wl-filter-open]');
  await page.waitForSelector('[data-wl-filter-sheet]');
  await shot(page, 'phone-filters');
  await page.selectOption('[data-wl-filter-sheet] select[data-wl-stage]', 'young');
  await settled(page);
  eq(await page.textContent('[data-wl-filter-open]'), 'Filters (1)', 'the button says one filter is on');
  // a0.8.4 look: on one line (it wrapped "Filters / (1)" on a phone)
  eq(await page.$eval('[data-wl-filter-open]', b => { const r = document.createRange(); r.selectNodeContents(b);
    return new Set([...r.getClientRects()].map(q => Math.round(q.top))).size; }), 1, '"Filters (1)" on one line');
  await page.keyboard.press('Escape');
  await page.waitForSelector('[data-wl-filter-sheet]', {state: 'detached'});
  const st = await page.$$eval('ul.wl-rows .wl-far', fs => fs.map(f => f.textContent));
  assert(st.length > 0 && st.every(t => t.startsWith('young')), 'the rows are the young words; Escape closed the sheet');
  // a0.8.4 look: the learning words, overdue -- the longest second lines ("learning · last asked: choose the missing
  // word" and "today (overdue)") -- stay inside the screen, and so does the sheet's every field (a row once widened
  // the page to 437 px, and the sheet with it, its selects cut at the screen's edge)
  await page.tap('[data-wl-filter-open]');
  await page.waitForSelector('[data-wl-filter-sheet]');
  await page.selectOption('[data-wl-filter-sheet] select[data-wl-stage]', 'learning');
  await settled(page);
  const wide = await page.evaluate(() => ({sw: document.scrollingElement.scrollWidth, iw: innerWidth, vw: visualViewport.width,
    sel: [...document.querySelectorAll('[data-wl-filter-sheet] select')].map(s => Math.round(s.getBoundingClientRect().right)),
    two: [...document.querySelectorAll('ul.wl-rows .wl-two')].map(t => [t.textContent, Math.round(t.lastChild.getBoundingClientRect().right)])
      .filter(t => t[1] > visualViewport.width).slice(0, 3)}));
  assert(wide.sw <= wide.vw && wide.iw <= wide.vw && wide.sel.every(r => r <= wide.vw) && !wide.two.length,
         'the learning words\' lines and the sheet\'s fields stay inside the screen: ' + JSON.stringify(wide));
  await page.selectOption('[data-wl-filter-sheet] select[data-wl-stage]', '');
  await settled(page);
  await page.keyboard.press('Escape');
  await page.waitForSelector('[data-wl-filter-sheet]', {state: 'detached'});
  // a Persian word set right
  const fa = await open(ctx, '/words/fa-en/list', 'fa phone');
  await fa.waitForSelector('ul.wl-rows [data-wl-row]');
  const pos = await fa.$eval('ul.wl-rows li:nth-child(1) .wl-row', a => {
    const w = a.querySelector('.wl-w').getBoundingClientRect(), m = a.querySelector('.wl-m').getBoundingClientRect();
    return {w: w.right, m: m.left, row: a.getBoundingClientRect().right, dir: a.querySelector('.wl-w').dir, lang: a.querySelector('.wl-w').lang};
  });
  assert(pos.w > pos.row - 8 && pos.m < pos.w, 'the Persian word sits at the right of its row, its meaning left of it');
  eq([pos.dir, pos.lang], ['rtl', 'fa'], 'and is marked right to left, in Persian');
  await search(fa, 'ميكنم');
  eq(await rowsShown(fa), ['میکنم'], 'Arabic letters typed (ي, ك) find the Persian word');
  await shot(fa, 'phone-persian');
  await ctx.close();
}

async function wordPage() {
  console.log('e) a word\'s page');
  const ctx = await ctxOf('computer');
  const page = await open(ctx, '/words/it-en/word/parola200', 'word page');
  await page.waitForSelector('[data-wl-forget]');
  await page.click('[data-wl-forget]');
  await page.waitForSelector('[data-wl-forget-sheet]');
  await shot(page, 'computer-word-forget');
  await page.click('[data-wl-where=plain]');
  await page.waitForFunction(() => document.body && /Not studied yet\./.test(document.body.textContent), null, {timeout: 8000});
  assert(true, 'Forget this word: the page then says "Not studied yet."');
  const list = await api('/words/api/list?code=it&gloss=en&stage=known&limit=200');
  const known = list.rows[1].key;
  const kp = await open(ctx, '/words/it-en/word/' + encodeURIComponent(known), 'known word page');
  await kp.waitForSelector('[data-wl-known]');
  assert(/Counted as known by the placement test/.test(await kp.textContent('[data-wl-known]')), 'a known word says so, and offers "Study it"');
  await ctx.close();
}

async function pairPage() {
  console.log('f) the pair\'s page: Your words; reset; bring back');
  for (const kind of ['computer', 'phone']) {
    const ctx = await ctxOf(kind);
    const page = await open(ctx, '/words/it-en/', 'pair ' + kind);
    await page.waitForSelector('[data-wl-open]');
    const n = (await api('/words/api/list?code=it&gloss=en&limit=1')).counts.all;
    eq(await page.textContent('[data-wl-open]'), `Your words (${n})`, `${kind}: "Your words" with the count`);
    if (kind === 'phone') {
      const h = await page.$eval('[data-wl-open]', e => e.getBoundingClientRect().height);
      assert(h >= 48, 'a finger\'s height');
      await shot(page, 'phone-pair');
      await ctx.close();
      continue;
    }
    await shot(page, 'computer-pair');
    await page.click('[data-wl-open]');
    await page.waitForURL(/\/words\/it-en\/list$/);
    assert(true, 'it opens the list');
    await page.goBack();
    await page.waitForSelector('[data-wl-open]');
    const plan = await api('/words/api/reset-plan?code=it&gloss=en');
    // "Reset this pair…" in the pair's settings (lib/words.js), opening this lane's sheet
    await page.click('details.wd-settings > summary');
    await page.click('[data-wd-reset]');
    await page.waitForSelector('[data-wl-reset-sheet]');
    const t = await page.textContent('[data-wl-reset-sheet] .wl-numbers');
    // (the words added by hand here have no answer yet: nothing of theirs goes, and the sheet does not name them)
    eq(plan.added, 0, 'the fixture\'s words added by hand are unanswered');
    eq(t, `Forget ${plan.words} words you have studied; the placement test is offered again, and the ${plan.known} words it counted as known are new again.`,
      'the reset says it in numbers before anything happens');
    await shot(page, 'computer-reset-sheet');
    await page.click('[data-wl-where=plain]');
    await page.waitForSelector('[data-wl-reset-confirm]');
    eq(await page.textContent('[data-wl-reset-confirm]'), 'Yes, reset this pair', 'a second press is asked');
    assert(await Deno.stat(`${TMP}/words/it-en/schedule/parola150.json`).then(() => true, () => false), 'nothing has changed yet');
    await shot(page, 'computer-reset-confirm');
    await page.click('[data-wl-reset-confirm]');
    await page.waitForSelector('[data-wl-reset-line] [data-wl-bring-back]');
    const line = await page.textContent('[data-wl-reset-line]');
    assert(new RegExp(`Bring back ${plan.words + plan.added} words`).test(line), 'the pair\'s page offers to bring them back: ' + line);
    const after = (await api('/words/api/list?code=it&gloss=en&limit=1')).counts;
    eq([after.studied, after.known], [0, 0], 'reset: no word studied, none known from the placement test');
    await shot(page, 'computer-reset-line');
    await page.click('[data-wl-reset-line] [data-wl-bring-back]');
    await page.waitForFunction(() => !document.querySelector('[data-wl-reset-line]') && document.querySelector('[data-wl-open]'), null, {timeout: 10000});
    const back = (await api('/words/api/list?code=it&gloss=en&limit=1')).counts;
    eq(back.all, n, 'brought back: every word is in the list again');
    await ctx.close();
  }
}

async function forgetAll() {
  console.log('h) "Forget all words…" on Your words');
  {
    const ctx = await ctxOf('computer');
    const page = await open(ctx, '/words/it-fr/list', 'empty pair');
    await settled(page);
    assert(/No word of this pair met yet/.test(await said(page)), 'it-fr: a pair with a pack and no word');
    eq(await page.locator('[data-wl-forget-all]').filter({visible: true}).count(), 0, 'a pair with no word at all: no "Forget all words…" drawn');
    await ctx.close();
  }
  {
    const ctx = await ctxOf('phone');
    const page = await open(ctx, '/words/it-en/list', 'phone forget-all');
    await settled(page);
    const b = page.locator('[data-wl-forget-all]');
    eq(await b.count(), 1, 'phone: "Forget all words…" is there');
    const where = await b.evaluate(e => {
      const rows = [...document.querySelectorAll('[data-wl-row]')], last = rows[rows.length - 1].getBoundingClientRect();
      const more = document.querySelector('[data-wl-more]').closest('p').getBoundingClientRect(), r = e.getBoundingClientRect();
      return {afterRows: r.top >= last.bottom - 0.5, afterMore: r.top >= more.bottom - 0.5, inBar: !!e.closest('.wl-bar'),
              h: Math.round(r.height), danger: e.classList.contains('wl-danger') && e.classList.contains('wd-btn'), text: e.textContent};
    });
    eq(where, {afterRows: true, afterMore: true, inBar: false, h: where.h, danger: true, text: 'Forget all words…'},
       'phone: at the foot of the list, after the rows and Show more, styled as the reset');
    assert(where.h >= 48, 'phone: a finger\'s height (' + where.h + ' px)');
    // the picture: a short list (a search), so the foot stays where it is when scrolled to
    await search(page, 'parola00');
    await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));
    await sleep(300);
    await shot(page, 'phone-forget-all-foot');
    await page.emulateMedia({colorScheme: 'dark'}); await sleep(200);
    await shot(page, 'phone-forget-all-foot-dark');
    await ctx.close();
  }
  const ctx = await ctxOf('computer');
  const page = await open(ctx, '/words/it-en/list', 'computer forget-all');
  await settled(page);
  const n = (await api('/words/api/list?code=it&gloss=en&limit=1')).counts.all;
  const b = page.locator('[data-wl-forget-all]');
  eq(await b.count(), 1, 'computer: "Forget all words…" is there');
  eq(await b.evaluate(e => [!!e.closest('.wl-bar') && e === e.closest('.wl-bar').lastElementChild,
                            e.classList.contains('wl-danger') && e.classList.contains('wd-btn'), e.textContent]),
     [true, true, 'Forget all words…'], 'computer: at the end of the search-and-filters row, styled as the reset');
  const bar = await page.$eval('.wl-bar', e => { const a = e.getBoundingClientRect(); return [...e.querySelectorAll('*')].filter(c => c.getClientRects().length).every(c => { const r = c.getBoundingClientRect(); return r.right <= a.right + 0.5 && r.left >= a.left - 0.5; }); });
  assert(bar, 'computer: everything in the bar inside it');
  // a filter on: the sheet still speaks of the whole pair
  await page.selectOption('[data-wl-filters] select[data-wl-stage]', 'learning');
  await settled(page);
  assert(/found, of/.test(await said(page)), 'a filter on: ' + await said(page));
  await shot(page, 'computer-forget-all-bar');
  await page.emulateMedia({colorScheme: 'dark'}); await sleep(200);
  await shot(page, 'computer-forget-all-bar-dark');
  await page.emulateMedia({colorScheme: 'light'});
  const plan = await api('/words/api/reset-plan?code=it&gloss=en');
  await b.click();
  await page.waitForSelector('[data-wl-reset-sheet] [data-wl-where=plain]');
  eq(await page.textContent('[data-wl-reset-sheet] .wl-numbers'),
     `Forget ${plan.words} words you have studied; the placement test is offered again, and the ${plan.known} words it counted as known are new again.`,
     'with a filter on, the sheet says the whole pair\'s numbers');
  const sheetText = await page.textContent('[data-wl-reset-sheet]');
  assert(/the pair’s reset, the same as “Reset this pair…” in the pair’s settings/.test(sheetText), 'the sheet says it is the pair\'s reset, also in the pair\'s settings');
  await shot(page, 'computer-forget-all-sheet');
  await page.click('[data-wl-where=plain]');
  await page.waitForSelector('[data-wl-reset-confirm]');
  eq(await page.textContent('[data-wl-reset-confirm]'), 'Yes, reset this pair', 'a second press is asked');
  await page.click('[data-wl-reset-confirm]');
  await page.waitForSelector('[data-wl-reset-sheet]', {state: 'detached'});
  await page.waitForSelector('#wl-root [data-wl-reset-line] [data-wl-bring-back]');
  await settled(page);
  const after = (await api('/words/api/list?code=it&gloss=en&limit=1')).counts;
  eq([after.studied, after.known], [0, 0], 'reset: no word studied, none known from the placement test');
  const kinds = await page.$$eval('[data-wl-row]', rs => [...new Set(rs.map(r => r.className))]);
  eq([kinds, (await rowsShown(page)).length, await page.$eval('select[data-wl-stage]', s => s.value)], [['wl-added'], after.all, ''],
     'the list, its filter cleared, holds only the words added by hand, waiting');
  const line = await page.textContent('#wl-root [data-wl-reset-line]');
  assert(new RegExp(`Bring back ${plan.words + plan.added} words`).test(line), 'Your words offers to bring them back: ' + line.replace(/\s+/g, ' '));
  await shot(page, 'computer-forget-all-after');
  await page.click('#wl-root [data-wl-reset-line] [data-wl-bring-back]');
  await page.waitForSelector('#wl-root [data-wl-reset-line]', {state: 'detached', timeout: 10000});
  await settled(page);
  eq((await api('/words/api/list?code=it&gloss=en&limit=1')).counts.all, n, 'brought back from Your words: every word again');
  assert(new RegExp('^' + n.toLocaleString('en') + ' words').test(await said(page)) || new RegExp('^' + n + ' words').test(await said(page)),
         'and the list says so: ' + await said(page));
  await ctx.close();
}

async function aboveTheBar() {
  console.log('g) above the app\'s gesture bar');
  const INSET = 24;
  // the four forms the Android lane measured on rc1 (Cancel/Done under the bar in each): a phone upright and sideways,
  // a tablet upright and sideways
  const FORMS = [['phone upright', 390, 844, 2], ['phone sideways', 915, 412, 2.625], ['tablet upright', 800, 1280, 2], ['tablet sideways', 1280, 800, 2]];
  const bad = [];
  const SHEET = '.wd-sheet-back:last-of-type .wd-sheet';
  // a button or field counts where it is shown: one in the sheet's body is looked at with the body scrolled to its
  // end (one still cut off by the body's own edge is reached by scrolling it); the body's foot and the buttons' row
  // must be above the bar, and the body must keep room to scroll in
  async function clear(page, what, inset) {
    await page.waitForSelector(SHEET);
    await sleep(150);
    const m = await page.evaluate(([sel, inset]) => {
      const sh = document.querySelector(sel), body = sh.querySelector('.wd-sheet-body'), acts = sh.querySelector('.wd-sheet-acts');
      body.scrollTop = body.scrollHeight;
      const r = sh.getBoundingClientRect(), br = body.getBoundingClientRect(), foot = innerHeight - inset;
      const round = x => Math.round(x * 10) / 10;
      const shown = [...sh.querySelectorAll('button, input, select, textarea')].filter(b => b.getClientRects().length)
        .filter(b => { if (!body.contains(b)) return true; const q = b.getBoundingClientRect(); return q.bottom > br.top && q.top < br.bottom; });
      const under = shown.map(b => [b.textContent.trim().slice(0, 24) || b.tagName, round(b.getBoundingClientRect().bottom)]).filter(b => b[1] > foot + 0.5);
      if (br.bottom > foot + 0.5) under.push(['the body\'s foot', round(br.bottom)]);
      if (getComputedStyle(acts).display !== 'none' && acts.getBoundingClientRect().bottom > foot + 0.5) under.push(['the buttons\' row', round(acts.getBoundingClientRect().bottom)]);
      return {top: Math.round(r.top), bottom: Math.round(r.bottom), foot, under, room: Math.round(br.height)};
    }, [SHEET, inset]);
    // every sheet is looked at before the part fails, so that a red names them all
    const line = `${what}: every button and field at or above ${m.foot} px (sheet ${m.top}–${m.bottom}, body ${m.room} px)`;
    if (m.top >= 0 && !m.under.length) assert(true, line);
    else { bad.push(line + ': ' + JSON.stringify(m.under)); console.log('  NOT', line + ': ' + JSON.stringify(m.under)); }
  }
  async function shut(page) {
    await page.keyboard.press('Escape');
    await page.waitForSelector('.wd-sheet-back', {state: 'detached'});
  }
  for (const [form, w, h, dpr] of FORMS) {
    const ctx = await browser.newContext({viewport: {width: w, height: h}, deviceScaleFactor: dpr, isMobile: true, hasTouch: true, userAgent: ANDROID});
    await ctx.addCookies([{name: 'parseh_mode', value: 'mobile', url: B}]);
    await ctx.addInitScript(() => { try { localStorage.setItem('parseh_mode', 'mobile'); } catch (e) {} });
    // what lib/appbridge.js's setInsets does on <html>, from the page's first moment
    await ctx.addInitScript(px => {
      const set = () => { const h = document.documentElement; if (h) h.style.setProperty('--app-inset-bottom', px + 'px'); return !!h; };
      if (!set()) document.addEventListener('readystatechange', set, {once: true});
    }, INSET);
    const at = what => `${form} ${w}×${h}, ${what}`;
    const list = await open(ctx, '/words/it-en/list', 'bar list ' + form);
    await list.waitForSelector('[data-wl-row]');
    await settled(list);
    if (await list.isVisible('[data-wl-filter-open]')) {
      await list.tap('[data-wl-filter-open]');
      await clear(list, at('the filters'), INSET);
      // a sheet taller than the screen: it still fits inside it, its body scrolls with room to do it, its buttons stay
      // above the bar
      const tall = await list.evaluate(sel => {
        const sh = document.querySelector(sel), body = sh.querySelector('.wd-sheet-body');
        const p = document.createElement('p'); p.style.height = '2000px'; p.textContent = 'tall'; body.appendChild(p);
        body.scrollTop = 400;
        return {top: Math.round(sh.getBoundingClientRect().top), scrolled: body.scrollTop, h: Math.round(sh.getBoundingClientRect().height), vh: innerHeight, room: body.clientHeight};
      }, SHEET);
      assert(tall.top >= 0 && tall.h <= tall.vh && tall.scrolled > 0 && tall.room >= 100,
        at('a sheet taller than the screen still fits, and its body scrolls in at least 100 px: ' + JSON.stringify(tall)));
      await clear(list, at('the filters, grown taller than the screen'), INSET);
      await shut(list);
    } else console.log(`  (${form}: the list is the table, its filters in the bar: no sheet)`);
    await list.close();
    // a phone's row opens the word's page: Forget and Add to a set… are there
    const word = await open(ctx, '/words/it-en/word/parola300', 'bar word ' + form);
    await word.waitForSelector('[data-wl-forget]');
    await word.tap('[data-wl-forget]');
    await clear(word, at('a word\'s Forget this word'), INSET);
    if (form === 'phone upright') await shot(word, 'phone-app-forget-sheet');
    await shut(word);
    await word.waitForSelector('[data-wl-set-open]');
    await word.tap('[data-wl-set-open]');
    await word.waitForSelector('[data-wl-set-sheet]');
    await clear(word, at('a word\'s Add to a set…'), INSET);
    await shut(word);
    await word.close();
    const pair = await open(ctx, '/words/it-en/', 'bar pair ' + form);
    await pair.waitForSelector('[data-wl-open]');
    await pair.waitForSelector('details.wd-settings [data-wd-reset]', {state: 'attached'});
    await pair.evaluate(() => { document.querySelector('details.wd-settings').open = true; });
    await pair.tap('[data-wd-reset]');
    await pair.waitForSelector('[data-wl-reset-sheet]');
    await clear(pair, at('Reset this pair…'), INSET);
    await shut(pair);
    const nb = await pair.$('[data-wl-sets-card] button:text-is("New set…")');
    if (nb) { await nb.tap(); await clear(pair, at('New set…'), INSET); await shut(pair); }
    // the pair's own Add a word (lib/words.js), the sheet the tablet drew on the gesture handle
    await pair.waitForSelector('[data-wd-add-here]');
    await pair.tap('[data-wd-add-here]');
    await clear(pair, at('the pair\'s Add a word'), INSET);
    await shut(pair);
    await pair.close();
    const study = await open(ctx, '/words/it-en/study', 'bar study ' + form);
    await study.waitForSelector('#btn-origin:visible', {timeout: 20000});
    await study.tap('#btn-origin');
    await clear(study, at('the study page\'s ⓘ'), INSET);
    await shut(study);
    await study.evaluate(() => document.querySelector('[data-wd-add][data-layout=mobile]').click());
    await clear(study, at('the study page\'s Add a word'), INSET);
    await shut(study);
    if (form === 'phone upright') {
      // the browser's own inset (a phone with a home bar, in a browser, not the app): told through the DevTools
      // protocol where this Chromium offers it
      const cdp = await ctx.newCDPSession(study);
      const SAFE = 34;
      const told = await cdp.send('Emulation.setSafeAreaInsetsOverride', {insets: {bottom: SAFE}}).then(() => true, e => String(e.message || e));
      if (told === true) {
        await study.evaluate(() => document.documentElement.style.setProperty('--app-inset-bottom', '0px'));
        await study.evaluate(() => document.querySelector('[data-wd-add][data-layout=mobile]').click());
        await clear(study, at(`the study page's Add a word, with the browser's safe-area inset (${SAFE} px)`), SAFE);
        await shut(study);
      } else console.log('  (this Chromium is not told a safe-area inset: ' + told.slice(0, 120) + ')');
    }
    await ctx.close();
  }
  eq(bad, [], 'no sheet has a button or a field under the gesture bar');
}

async function perUnit() {
  console.log('j) one row per unit');
  const dir = `${TMP}/words/it-en/schedule`;
  await Deno.mkdir(dir, {recursive: true});
  await Deno.remove(`${dir}/banca.json`).catch(() => {});
  const at = new Date(Date.now() - 3 * 86400000).toISOString(), soon = new Date(Date.now() + 5 * 86400000).toISOString();
  const doc = (state, due, interval) => ({head: 'banca', trans: '', level: 1, rank: 50, introduced: at,
    state: {state, reps: 2, last_review: at, due, interval, step: 0, ease: 2.5, lapses: 0},
    history: [{at, rating: 'good', result: 'right', before: 'new', form: 2, trans: ''}]});
  await Deno.writeTextFile(`${dir}/banca%7Cbank.json`, JSON.stringify(doc('review', soon, 8)));
  await Deno.writeTextFile(`${dir}/banca%7Cbench.json`, JSON.stringify(doc('learning', at, 0)));
  const r = (await api('/words/api/list?code=it&gloss=en&q=banca')).rows.find(x => x.key === 'banca');
  eq(r.per_unit.map(u => [u.unit, u.meaning, u.stage]), [['banca|bank', 'bank', 'young'], ['banca|bench', 'bench', 'learning']],
     'the list door: banca\'s two units, each its meaning and stage');
  for (const kind of ['computer', 'phone']) {
    const ctx = await ctxOf(kind);
    const page = await open(ctx, '/words/it-en/list', 'per unit ' + kind);
    await settled(page);
    await search(page, 'banca');
    eq(await rowsShown(page), ['banca|bank', 'banca|bench'], `${kind}: banca is two rows, one per unit`);
    eq(await page.$$eval('[data-wl-row] .wl-m', ms => ms.map(m => m.textContent)), ['bank', 'bench'], `${kind}: each its own meaning`);
    // (on the phone "bank" is learning too: the computer studied it again just before)
    eq(await page.$$eval('[data-wl-row] .wl-far', ms => ms.map(m => /^learning/i.test(m.textContent))), kind === 'computer' ? [false, true] : [true, true],
       `${kind}: each its own stage`);
    assert((await page.$$eval('[data-wl-row] a', as => as.map(a => a.getAttribute('href')))).every(h => /word\/banca$/.test(h)),
           `${kind}: each opens the word's page`);
    await shot(page, `per-unit-${kind}`);
    if (kind === 'computer') {
      const bank = await Deno.readTextFile(`${dir}/banca%7Cbank.json`);
      await page.locator('[data-wl-row="banca|bank"] [data-wl-again]').click();
      await until(async () => JSON.parse(await Deno.readTextFile(`${dir}/banca%7Cbank.json`)).again, 8000, 'bank studied again');
      eq(JSON.parse(await Deno.readTextFile(`${dir}/banca%7Cbench.json`)).again === undefined, true,
         'computer: Study again on the "bank" row moves that unit alone');
      assert(bank !== await Deno.readTextFile(`${dir}/banca%7Cbank.json`), 'computer: and "bank"\'s schedule changed');
      eq(await page.locator('[data-wl-row="banca|bench"] [data-wl-row-forget-unit]').getAttribute('data-wl-row-forget-unit'), 'banca|bench',
         'computer: Forget… on a unit\'s row forgets that unit');
    }
    await ctx.close();
  }
}

try {
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
  await computer();
  await forgetting();
  await narrow();
  await phone();
  await wordPage();
  await aboveTheBar();
  await pairPage();
  await forgetAll();
  await perUnit();
} catch (e) { failure = e; }

console.log('i) nothing went wrong');
if (browser) await browser.close();
try { hub.kill('SIGTERM'); } catch (_) {}
await hub.status;
const fails = [];
try {
  eq(errors, [], 'no page threw or logged an error');
  const out = log.join('');
  assert(!/Traceback/.test(out), 'the server printed no traceback' + (/Traceback/.test(out) ? ': ' + out.slice(out.indexOf('Traceback'), out.indexOf('Traceback') + 900) : ''));
  eq((await run(PY, ['-c', OWN])).out, configBefore, 'the checkout\'s config/ is as it was');
} catch (e) { fails.push(String(e.message || e)); }
console.log('\n' + passed + ' checks passed');
if (failure) console.log(failure.stack || failure);
if (fails.length) console.log('\nFAILED:\n  ' + fails.join('\n  '));
await Deno.remove(TMP, {recursive: true}).catch(() => {});
Deno.exit(failure || fails.length ? 1 : 0);
