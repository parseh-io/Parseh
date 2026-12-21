// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_cram.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// a0.8.5, STUDY AGAIN AND CRAM… DRIVEN on the REAL hub (tests/words_list_harness.py's tree: the Italian pack grown by
// 420 words, 340 met, 10 counted as known by the placement test), a mouse at 1280x800 and a finger at 390x844
// (TODOs/PROMPT-a0.8.5-words-bump-and-cram.md):
//
//  a) THE PAIR'S PAGE: Cram… beside Study on a topic's row and on a set's row (Study, Cram…, More…); an empty set's
//     Cram… greyed with its reason
//  b) THE SHEET: two choices, each with how many words it draws -- the numbers the store's cram-plan gives; the choice
//     made last is chosen already, and kept as the pair's setting
//  c) A CRAM: "Cram · <topic> · 1 of N", the line that nothing changes, every word of the choice; a wrong answer comes
//     back before the end; the end says how many and how many right at the first try, Cram again and Back
//  d) IT CHANGES NOTHING: every file of the pair's folder byte for byte, Your words' counts the same
//  e) A SET's cram, on the phone; a choice with none greyed with its reason
//  f) STUDY AGAIN on Your words (computer): on a studied row only, one press, the row says it, Undo puts the file back
//     byte for byte; on the phone it is on the word's page, under the schedule
//  i) NOTHING WENT WRONG: no page error, no traceback, the checkout's config/ as it was
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const THEME = Deno.env.get('WORDS_THEME') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-words-cram-'});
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
  await page.screenshot({path: `${SHOTS}/${name}${THEME ? '-' + THEME : ''}.png`, fullPage: full});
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
  // WORDS_THEME=dark: the same run in the dark theme, for the pictures
  if (THEME) await ctx.addInitScript(t => { try { localStorage.setItem('parseh_theme', t); } catch (e) {} }, THEME);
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
async function answerAny(page, how, override = false) {
  const vis = sel => page.locator(sel).first().isVisible().catch(() => false);
  const press = sel => how === 'tap' ? page.locator(sel).first().tap() : page.locator(sel).first().click();
  const r = await cur(page);
  if (await vis('#btn-show')) await press('#btn-show');
  else if (r && r.match && r.match.rows) {
    // MATCH THE MEANINGS (tests/words_match.mjs's way): each place tapped, then its word; two swapped, so it is wrong
    const rows = r.match.rows, order = rows.map((_x, i) => i), others = order.filter(i => !rows[i].card);
    if (others.length >= 2) [order[others[0]], order[others[1]]] = [order[others[1]], order[others[0]]];
    for (let i = 0; i < rows.length; i++) {
      const drop = page.locator(`#study-stage .ex-match-drop[data-answer="p${i}"]`);
      if (await drop.locator(`.ex-item[data-item="p${order[i]}"]`).count()) continue;
      await (how === 'tap' ? drop.tap() : drop.click());
      const pick = page.locator(`#study-stage .ex-cloud .ex-cloud-pick[data-pick="p${order[i]}"]`);
      await (how === 'tap' ? pick.tap() : pick.click());
      await until(() => drop.locator('.ex-item').count(), 4000, 'the word in place ' + i);
    }
    if (await vis('#btn-check')) await press('#btn-check');
  } else {
    const FIELD = '#study-stage input[type=text], #study-stage textarea, #study-stage .ex-translate-input, #study-stage input:not([type])';
    if (await vis(FIELD)) await page.locator(FIELD).first().fill('xyz');
    else if (await vis('#study-stage .ex-choice, #study-stage button.ex-opt, #study-stage [data-choice]')) await press('#study-stage .ex-choice, #study-stage button.ex-opt, #study-stage [data-choice]');
    if (await vis('#btn-check')) await press('#btn-check');
  }
  // what follows the answer comes a moment later: the rating bar (rated by hand) or Next (judged)
  await page.waitForFunction(() => [document.querySelector('#rating-bar'), document.querySelector('#btn-next')]
    .some(b => b && !b.hidden && b.offsetParent), null, {timeout: 8000}).catch(() => {});
  if (await vis('#rating-bar:not([hidden])')) {
    await press(override ? '#rating-bar [data-rating="good"]' : '#rating-bar [data-rating="again"]');
  } else {
    try { await page.locator('#btn-next').waitFor({state: 'visible', timeout: 8000}); }
    catch (_) {
      const shown = await page.$$eval('button:not([hidden]), #study-result', bs => bs.filter(b => b.offsetParent).map(b => (b.id || b.className) + '=' + b.textContent.trim().slice(0, 60)));
      throw Error('FAIL: an exercise this suite cannot answer: ' + JSON.stringify(shown) + ' ' + JSON.stringify(await cur(page)).slice(0, 300));
    }
    if (override && await vis('#btn-override:not([hidden])')) {
      await press('#btn-override');
      await until(() => page.locator('#study-result').textContent().then(t => /Counted as right|Right/.test(t)), 8000, 'counted right');
    }
  }
  await page.locator('#btn-next').waitFor({state: 'visible', timeout: 8000});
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


const snapshot = async () => {
  const out = {};
  async function walk(d) {
    for await (const e of Deno.readDir(d)) {
      const p = d + '/' + e.name;
      if (e.isDirectory) await walk(p);
      else out[p.slice(TMP.length)] = await Deno.readTextFile(p);
    }
  }
  await walk(`${TMP}/words/it-en`);
  // in the order of the names, not of the directory's listing (a file written again moves in it)
  return Object.fromEntries(Object.keys(out).sort().map(k => [k, out[k]]));
};
const counts = async () => (await api(`/words/api/list?${P}&limit=1`)).counts;
const said = page => page.locator('#study-counts').textContent();

// ONE CRAM, driven to its end: a word met for the first time is answered as one who does not know it (the wrong answer
// brings it back); the second time "I was right" counts it right.  -> {units: every unit asked, first: right at the
// first try, came back: a unit asked twice}
async function cramThrough(page, how) {
  const asked = [], seen = new Set();
  for (let turn = 0; turn < 400; turn++) {
    await page.waitForFunction(() => !document.querySelector('#study-cram-done')?.hidden ||
      (window.ParsehWords?.study?.current() && !document.querySelector('#btn-next:not([hidden])')), null, {timeout: 20000});
    if (!(await page.locator('#study-cram-done').isHidden())) break;
    const r = await cur(page);
    const again = seen.has(r.unit);
    asked.push(r.unit);
    seen.add(r.unit);
    const before = await seqOf(page);
    if (again) {
      // the second time: wrong first, then "I was right" -- counted right, inside the cram only
      await answerAny(page, how, true);
    } else await answerAny(page, how);
    await until(async () => (await seqOf(page)) !== before || !(await page.locator('#study-cram-done').isHidden()), 15000, 'the next cram exercise');
  }
  return asked;
}

async function computer() {
  const ctx = await ctxOf('computer');
  console.log('a) the pair\'s page: Cram… on topics and sets');
  // a set with words met and one never met, and an empty set
  const met = (await api(`/words/api/list?${P}&stage=learning&order=alpha&limit=6`)).rows.map(r => r.key);
  const fresh = (await api(`/words/api/list?${P}&stage=known&order=alpha&limit=2`)).rows.map(r => r.key);
  const SID = (await api('/words/api/set-make', {code: 'it', gloss: 'en', name: 'Kitchen'})).id;
  for (const k of [...met.slice(0, 3), fresh[0]]) await api('/words/api/set-put', {code: 'it', gloss: 'en', id: SID, word: k});
  const EMPTY = (await api('/words/api/set-make', {code: 'it', gloss: 'en', name: 'Empty one'})).id;
  let page = await open(ctx, '/words/it-en/', 'pair computer');
  await page.waitForSelector('[data-wl-sets-card] [data-wl-set]');
  eq(await page.$$eval(`[data-wl-set="${SID}"] .wl-set-acts > *`, a => a.map(x => x.textContent)), ['Study', 'Cram…', 'More…'],
     'a set\'s row: Study, Cram…, More…');
  const emptyCram = page.locator(`[data-wl-set="${EMPTY}"] [data-wl-set-cram]`);
  assert(await emptyCram.isDisabled() && /first/i.test(await emptyCram.getAttribute('title') || ''), 'an empty set\'s Cram… greyed, with its reason');
  if (await page.locator('[data-wd-tp-toggle]').getAttribute('aria-expanded') !== 'true') await page.locator('[data-wd-tp-toggle]').click();
  await page.locator('[data-topics] li[data-topic]').first().waitFor();
  // a topic with words met (the first row, "added by me", holds words added and still waiting: none met)
  let TOPIC = null;
  for (const t of await page.$$eval('[data-topics] li[data-topic]', ls => ls.map(l => l.getAttribute('data-topic')))) {
    if (!/^set:/.test(t) && (await api(`/words/api/cram-plan?${P}&topic=${encodeURIComponent(t)}`)).met >= 2) { TOPIC = t; break; }
  }
  assert(TOPIC, 'a topic with two words met or more');
  const row = page.locator(`[data-topics] li[data-topic="${TOPIC}"]`);
  eq(await row.locator('.wd-btn').allTextContents(), ['Study…', 'Cram…'], 'a topic\'s row: Study… (What to study, on this topic: a0.8.5 point 5) and Cram…');

  console.log('b) the sheet');
  await row.locator('[data-wd-cram-topic]').click();
  await page.waitForSelector('[data-wd-cram-sheet]');
  const plan = await api(`/words/api/cram-plan?${P}&topic=${encodeURIComponent(TOPIC)}`);
  const choices = await page.$$eval('[data-wd-cram-sheet] [data-wd-cram]', bs => bs.map(b => [b.getAttribute('data-wd-cram'), b.textContent.replace(/\s+/g, ' ').trim(), b.disabled]));
  eq(choices.map(c => c[0]), ['met', 'all'], 'two choices: your words, every word');
  assert(choices[0][1].includes('Your words in this topic') && choices[0][1].includes(String(plan.met)), 'your words, with the plan\'s number: ' + choices[0][1]);
  assert(choices[1][1].includes('Every word of the topic') && choices[1][1].includes(String(plan.all)), 'every word, with the plan\'s number: ' + choices[1][1]);
  assert(await page.locator('[data-wd-cram-sheet] [data-wd-cram="met"]').evaluate(b => b.classList.contains('wd-primary')), 'the choice made last (the default: your words) is chosen already');
  await shot(page, 'computer-cram-sheet');
  await page.locator('[data-wd-cram-sheet] [data-wd-cram="met"]').click();
  await page.waitForURL(/\/study\?.*cram=met/);
  await page.waitForSelector('#study-stage .exercise');
  const snap = await snapshot();
  const before = await counts();

  console.log('c) a cram');
  const total = plan.met;
  assert(new RegExp('^Cram · .+ · 1 of ' + total + '$').test(await said(page)), 'the bar: ' + await said(page));
  assert(/nothing you answer here changes when a word comes back/i.test(await page.locator('[data-wd-cram-line]').textContent()), 'the line that nothing changes');
  await shot(page, 'computer-cram-session');
  const asked = await cramThrough(page, 'click');
  eq(new Set(asked).size, total, 'every word of the choice was asked');
  assert(asked.length > total, 'a wrong answer came back before the end: ' + asked.length + ' asked for ' + total);
  const end = (await page.locator('[data-wd-cram-said]').textContent()).replace(/\s+/g, ' ');
  // right at the first try = asked once (a wrong one goes to the end of the queue and is asked again)
  const once = [...new Set(asked)].filter(u => asked.filter(x => x === u).length === 1).length;
  eq(end, total + (total === 1 ? ' word' : ' words') + ' · ' + once + ' right at the first try', 'the end: how many, how many right at the first try');
  eq(await page.locator('#study-cram-done a, #study-cram-done button').allTextContents(), ['Cram again', 'Back'], 'Cram again and Back');
  await shot(page, 'computer-cram-end');

  console.log('d) it changed nothing');
  eq(await snapshot(), snap, 'every file of words/it-en byte for byte');
  eq(await counts(), before, 'Your words\' counts the same');
  await page.locator('[data-wd-cram-again]').click();
  await page.waitForSelector('#study-stage .exercise');
  assert(new RegExp('^Cram · .+ · 1 of ' + total + '$').test(await said(page)), 'Cram again: the same choice from the start');
  await page.locator('[data-wd-cram-again]').count();
  await page.goBack().catch(() => {});

  console.log('f) Study again on Your words');
  page = await open(ctx, '/words/it-en/list?order=alpha', 'list computer');
  await settled(page);
  const studied = (await api(`/words/api/list?${P}&stage=known&order=alpha&limit=200`)).rows.find(r => r.kind === 'studied') ||
    (await api(`/words/api/list?${P}&order=alpha&limit=400`)).rows.find(r => r.kind === 'studied' && r.stage !== 'learning');
  await page.fill('[data-wl-q]', studied.head);
  await until(async () => (await rowsShown(page)).includes(studied.key), 8000, 'the row of ' + studied.head);
  const r1 = page.locator(`[data-wl-row="${studied.key}"]`);
  eq(await r1.locator('[data-wl-again]').textContent(), 'Study again', 'a studied word\'s row has Study again');
  const raw = await snapshot();
  await r1.locator('[data-wl-again]').click();
  await until(() => r1.textContent().then(t => /learning/.test(t) && /now/.test(t) && /first in your next session/.test(t)), 8000, 'the row to say it');
  assert(true, 'the row says it at once: ' + (await r1.textContent()).replace(/\s+/g, ' '));
  await shot(page, 'computer-list-study-again');
  assert(JSON.stringify(await snapshot()) !== JSON.stringify(raw), 'the word\'s schedule changed');
  await page.locator('[data-wl-again-undo]').click();
  await until(async () => JSON.stringify(await snapshot()) === JSON.stringify(raw), 8000, 'Undo to put the file back')
    .catch(async e => { const now = await snapshot();
      throw Error(e.message + ': ' + [...new Set([...Object.keys(raw), ...Object.keys(now)])].filter(k => raw[k] !== now[k])
        .map(k => `${k}\n  was ${(raw[k] || '(none)').slice(0, 400)}\n  now ${(now[k] || '(none)').slice(0, 400)}`).join('\n')); });
  assert(true, 'Undo put the word\'s file back byte for byte');
  const newRow = (await api(`/words/api/list?${P}&stage=new&order=alpha&limit=1`)).rows[0];
  if (newRow) {
    await page.fill('[data-wl-q]', newRow.head);
    await until(async () => (await rowsShown(page)).includes(newRow.key), 8000, 'a new word\'s row');
    eq(await page.locator(`[data-wl-row="${newRow.key}"] [data-wl-again]`).count(), 0, 'a new word has no Study again');
  }
  await ctx.close();
  return {SID, met, fresh};
}

async function phone(S) {
  const ctx = await ctxOf('phone');
  console.log('e) a set\'s cram on the phone');
  // a set of words never met: Your words greyed, with its reason
  const NEW = (await api('/words/api/set-make', {code: 'it', gloss: 'en', name: 'Never met'})).id;
  await api('/words/api/set-put', {code: 'it', gloss: 'en', id: NEW, word: S.fresh[1]});
  let page = await open(ctx, '/words/it-en/', 'pair phone');
  await page.waitForSelector(`[data-wl-set="${NEW}"] [data-wl-set-cram]`);
  await page.locator(`[data-wl-set="${NEW}"] [data-wl-set-cram]`).tap();
  await page.waitForSelector('[data-wd-cram-sheet]');
  const met = page.locator('[data-wd-cram-sheet] [data-wd-cram="met"]');
  assert(await met.isDisabled() && /none|not met|no word/i.test(await met.textContent()), 'Your words greyed, with its reason: ' + (await met.textContent()).replace(/\s+/g, ' '));
  await shot(page, 'phone-cram-sheet-none');
  await page.keyboard.press('Escape');
  await page.locator(`[data-wl-set="${S.SID}"] [data-wl-set-cram]`).tap();
  await page.waitForSelector('[data-wd-cram-sheet]');
  const snap = await snapshot();
  await page.locator('[data-wd-cram-sheet] [data-wd-cram="all"]').tap();
  await page.waitForURL(/cram=all/);
  await page.waitForSelector('#study-stage .exercise');
  assert(/^Cram · Kitchen · 1 of 4$/.test(await said(page)), 'the set by its name, every word of it: ' + await said(page));
  await shot(page, 'phone-cram-session');
  const asked = await cramThrough(page, 'tap');
  eq(new Set(asked).size, 4, 'the set\'s four words');
  // the choice (every word) was kept as the pair's setting: the snapshot differs only by pair.json
  const now = await snapshot();
  eq(Object.keys(now).filter(k => now[k] !== snap[k]).map(k => k.split('/').pop()), ['pair.json'], 'the cram wrote nothing; the choice made is the pair\'s setting');
  eq((await api(`/words/api/state?${P}`)).settings.cram_met, false, 'the choice made last: every word');
  await shot(page, 'phone-cram-end');

  console.log('f) Study again on the word\'s page');
  // a word where Study again changes something (a0.8.5's look-and-use review): not one learning on its first step
  // and due now -- that one is where Study again would put it, and its page has no button
  const rows = (await api(`/words/api/list?${P}&limit=400`)).rows.filter(r => r.kind === 'studied');
  const moot = rows.find(r => r.again_moot), w = rows.find(r => !r.again_moot && r.stage !== 'new' && !r.again);
  assert(moot && w, 'the fixture has both: a word due now on its first step, and a word Study again moves');
  const k = w.key;
  page = await open(ctx, `/words/it-en/word/${moot.file}`, 'word phone (due now)');
  await page.waitForSelector('h2');
  eq(await page.locator('[data-wd-again]').count(), 0, `${moot.key}, learning on its first step and due now: no Study again`);
  await page.close();
  page = await open(ctx, '/words/it-en/list', 'list phone');
  await settled(page);
  eq(await page.locator('[data-wl-again]').count(), 0, 'no Study again in the phone\'s rows');
  page = await open(ctx, `/words/it-en/word/${w.file}`, "word phone");
  const b = page.locator('[data-wd-again]');
  await b.waitFor();
  eq(await b.textContent(), 'Study again', 'the word\'s page: Study again, under the schedule');
  const line = page.locator('[data-wd-again-said]'), was = await line.textContent();
  eq(was, 'Back to learning, and first in your next session:', 'the line says what the button does');
  const fileBefore = (await schedules())[w.file + '.json'];
  await b.tap();
  await until(() => line.textContent().then(t => t !== was), 8000, 'the line');
  eq(await line.textContent(), 'learning · comes back: now · first in your next session', 'it says so at once');
  assert(await b.isHidden(), 'and the button is gone');
  const u = (await api(`/words/api/word?${P}&key=${encodeURIComponent(k)}`)).units;
  assert(u.some(x => x.again && (x.state === 'learning' || x.state === 'relearning')), 'the word\'s schedule: learning (or relearning), studied again');
  await shot(page, 'phone-word-study-again');
  await page.locator('[data-wl-again-undo]').tap();
  await until(() => line.textContent().then(t => t === was), 8000, 'the line back');
  assert(await b.isVisible(), 'Undo: the line and the button back');
  eq((await schedules())[w.file + '.json'], fileBefore, 'Undo: the word\'s file byte for byte');
  await ctx.close();
}

try {
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), args: ['--no-sandbox']});
  const S = await computer();
  await phone(S);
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
console.log(`\nwords_cram: ${passed} passed`);
