// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium, webkit } from 'npm:playwright-core@1.52.0';
import { launch as firefoxLaunch } from './lib/firefox_webdriver.mjs';
import { checks, still, until } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_ui_review.mjs
//      ENGINES=chromium,firefox,webkit for the layout part (default: chromium and firefox, and webkit where
//      PLAYWRIGHT_BROWSERS_PATH holds Playwright's WebKit -- the line says so when it does not)
//      ONLY=a2,b1,... runs those sections alone; WORDS_SHOTS=<dir> keeps a picture of each section
//
// a0.8.5, THE COORDINATOR'S UI REVIEW OF THE WORDS PAGES, CORRECTED (TODOs/PROMPT-a0.8.5-words-ui-review.md), driven
// on the REAL hub over tests/words_list_harness.py's tree (the Italian pack grown by 420 words, 313 studied by a
// script, the Persian pack), with two sets of long names, one word forgotten, and 0 to 3 made-up partner devices
// (a file the server reads at each question: the sheets then offer "every device" and "this device only").  Each
// finding is measured on what is drawn -- rectangles, scrollWidth, the text shown, computed styles -- never on a CSS
// property alone:
//   A2  no Words page, and no sheet open on one, is wider than the screen at 320, 360, 390 and 412 px   (3 engines)
//   A3  the study page's bar is one line, as tall as the other pages' bar, from 320 px up                (3 engines)
//   A4  the sheets' notes with 1, 2 and 3 partners; "its answer" / "its 5 answers"; set names in quotes and "sets:"
//   B1  a choice sheet: one column of same-width choices, each with its note inside; Cancel apart, its normal
//       height                                                                                          (3 engines)
//   B2  Forgotten recently reached from the top of 340 words: a How far choice, and a line under the counts
//   C1  the table's headers stay under the search bar; C2 a row's texts and buttons on one line
//   D1  the pair page: Study first, then Your words and sets, then Levels; D2 one filled button; D3 the explanation
//       cards folded, saying what they offer; D4 a set's row: its name the link, Study, More…; D5 one danger style,
//       last in its group; D6 "Italiano (Italian)"; the pack card never offers Get the sentences again and Build it
//       again both
//   E1-E4 the word page: Forget at the foot, the typing choice's button on its own line, one set a line, one style
//       of date
//   F1  the word keeps its case in a heading, and a phone's heading is small; F2 a way back on Your words and on a
//       word's page
//   G1  after a wrong choice the blank holds the right word; G2 one type for the study page's controls; G3 the
//       "No translator" line never justified
//   H5  only a due word's time is coloured
//   X3  a set deleted elsewhere already: the page says so and lets it go, no error
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const ONLY = (Deno.env.get('ONLY') || '').split(',').filter(Boolean);
const want = k => !ONLY.length || ONLY.includes(k);
let TMP = '';   // the launcher's tree, once built
const td = new TextDecoder();
const ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36';
const errors = [];
// a check that fails is written down and the step goes on (only a thrown error ends a step): the toolbox's soft
// check, each failure named with its section
const T = checks('words_ui_review');
let CUR = '';
const soft = (v, m) => { if (v) T.check(!!v, m); else T.failed(CUR + ' -- ' + m); };
const softEq = (a, b, m) => {
  const ok = JSON.stringify(a) === JSON.stringify(b);
  if (ok) T.check(ok, m); else T.failed(`${CUR} -- ${m}\n     got  ${JSON.stringify(a)}\n     want ${JSON.stringify(b)}`);
};
async function section(name, fn) {
  CUR = name;
  try { await fn(); } catch (e) {
    T.failed(name + ' -- ' + String(e && e.message || e).split('\n').slice(0, 6).join('\n     '));
  }
}
// the page laid out: the place and width of what is drawn, stood still (fonts in, sheets and scrolls ended)
const LAID = `return [...document.querySelectorAll('main *, header *, .wd-sheet *')].filter(e => e.getClientRects().length).slice(0, 600)
  .map(e => { const r = e.getBoundingClientRect(); return Math.round(r.top) + ':' + Math.round(r.left) + ':' + Math.round(r.width); }).join(',');`;
const laidOut = (read, what) => still(read, what + ' laid out', {quiet: 300, ms: 15000});
const pageLaid = (page, what) => laidOut(() => page.evaluate(new Function(LAID)), what);
async function run(args) {
  const o = await new Deno.Command(PY, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const configBefore = (await run(['-c', OWN])).out;

// two sets of long names holding three studied words; a word answered once and one answered five times (A4)
const PREP = String.raw`
import glob, json, os, sys
sys.path.insert(0, 'lib')
import wordstore
wordstore.WORDS_DIR = os.path.join(sys.argv[1], 'words')
d = wordstore.pair_dir('it', 'en')
a = wordstore.make_set('it', 'en', 'In the kitchen')['id']
b = wordstore.make_set('it', 'en', 'Colours and shapes for the weekend trip to the sea')['id']
studied = []
for f in sorted(glob.glob(os.path.join(d, 'schedule', 'parola*.json'))):
    j = json.load(open(f, encoding='utf-8'))
    if len(j.get('history') or []) >= 1:
        studied.append((f, j))
for f, j in studied[:3]:
    for sid in (a, b):
        wordstore.put_in_set('it', 'en', sid, j['head'])
one, five = studied[3], studied[4]
one[1]['history'] = one[1]['history'][:1]
five[1]['history'] = (five[1]['history'] * 5)[:5]
for f, j in (one, five):
    wordstore._write_json(f, j)
print(json.dumps({'sets': [a, b], 'in_sets': studied[0][1]['head'], 'one': one[1]['head'], 'five': five[1]['head']}))
`;
let MADE = null;

// the hub, with as many made-up partners as partners.json says at each question (wordlist._partners)
const SERVE = String.raw`
import json, sys
from pathlib import Path
tree, port, repo = Path(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(repo / 'tests'))
import words_harness
words_harness.point(tree)
import syncexchange
import wordlist
def partners():
    try:
        return json.loads((tree / 'partners.json').read_text())
    except Exception:
        return []
wordlist._partners = partners
syncexchange.quiet_ok = lambda uids: {'ok': True}
syncexchange.sync_reachable = lambda uids, why='': None
words_harness.serve_it(tree, port)
`;
const NAMES = ['Pixel 8', 'the kitchen tablet', 'the office laptop'];
async function partners(n) {
  await Deno.writeTextFile(`${TMP}/partners.json`, JSON.stringify(NAMES.slice(0, n).map((x, k) => ({id: '0123456789abcde' + k, name: x}))));
}
// the hub: the inline program over the launcher's tree, which the suite builds before the start (the Italian
// pack, the sets, no partner)
const hub = await startServer({program: SERVE, args: ['{tree}', '{port}', root], ready: '/__activity', ms: 90000,
  build: async tree => {
    TMP = tree;
    const built = await run(['tests/words_list_harness.py', 'build', TMP]);
    if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
    const prep = await run(['-c', PREP, TMP]);
    if (prep.code) throw Error('the sets could not be made:\n' + prep.err);
    MADE = JSON.parse(prep.out.trim().split('\n').pop());
    await partners(0);
  }});
const B = hub.base;
const post = async (path, body) => (await fetch(B + path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})).json();
const get = async path => (await fetch(B + path)).json();
// one word forgotten (B2)
await post('/words/api/forget', {code: 'it', gloss: 'en', key: 'parola030', where: 'everywhere'});
const WORD = MADE.in_sets;          // a studied word in both sets

/* ================================================================ the layout part, in three engines */
// run in the page (function bodies: WebDriver's execute takes one)
const SHEET_IN = `
  const s = [...document.querySelectorAll('.wd-sheet, .m-dsheet, [role=dialog]')].filter(e => e.getClientRects().length);
  const r = s.map(e => e.getBoundingClientRect());
  return {open: s.length, wide: document.scrollingElement.scrollWidth, client: document.documentElement.clientWidth,
          out: r.filter(x => x.left < -0.5 || x.right > innerWidth + 0.5).map(x => Math.round(x.left) + '..' + Math.round(x.right))};`;
const PAGE_IN = `return {wide: document.scrollingElement.scrollWidth, client: document.documentElement.clientWidth,
  widest: [...document.querySelectorAll('main *')].filter(e => e.getClientRects().length && e.getBoundingClientRect().right > innerWidth + 0.5)
           .slice(0, 3).map(e => e.tagName + '.' + e.className + ' ' + Math.round(e.getBoundingClientRect().right))};`;
const CLOSE = `const x = [...document.querySelectorAll('.wd-sheet .wd-x, [role=dialog] .wd-x')].find(e => e.getClientRects().length);
  if (x) x.click(); else document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); return true;`;
const click = sel => `const e = document.querySelector(${JSON.stringify(sel)}); if (!e) return false; e.scrollIntoView({block: 'center'}); e.click(); return true;`;
const shownJs = sel => `return !!document.querySelector(${JSON.stringify(sel)}) && [...document.querySelectorAll(${JSON.stringify(sel)})].some(e => e.getClientRects().length);`;
const SHEETS = {
  door: [],
  pair: [['the reset sheet', `const d = document.querySelector('details.wd-settings'); if (d) d.open = true; ` + click('[data-wd-reset]').replace('return true;', '') + ' return !!document.querySelector("[data-wd-reset]");'],
         ['the new set sheet', click('[data-wl-set-new]')],
         ['a set\'s More… sheet', click('[data-wl-set-more]')],
         ['Add a word', click('[data-wd-add-here]')]],
  list: [['the filters sheet', click('[data-wl-filter-open]')]],
  word: [['the forget sheet', click('[data-wl-forget]')], ['the add-to-set sheet', click('[data-wl-set-open]')]],
  study: [['Add a word', `const b = [...document.querySelectorAll('[data-wd-add]')].find(e => e.getClientRects().length); if (!b) return false; b.click(); return true;`]],
};
const PAGES = [['door', '/words/?all', '[data-words-page=door] .wd-card, [data-words-page=door] a'],
               ['pair', '/words/it-en/', '[data-wd-levels-card]'],
               ['list', '/words/it-en/list', '[data-wl-row]'],
               ['word', `/words/it-en/word/${WORD}`, '[data-wl-sets] .wd-btn'],
               ['study', '/words/it-en/study', '#study-stage .exercise, #study-done:not([hidden])']];
// the visible bar of a page, and the line its controls sit on
const BAR = `
  const bar = [...document.querySelectorAll('header.topbar, header.m-topbar, .parseh-bar')].find(e => e.getClientRects().length && getComputedStyle(e).display !== 'none');
  if (!bar) return null;
  const r = bar.getBoundingClientRect();
  const kids = [...bar.querySelectorAll('a, button, .brand, .m-where, .where')].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden');
  const tops = kids.map(e => e.getBoundingClientRect()).map(x => x.top + x.height / 2);
  return {h: Math.round(r.height), spread: tops.length ? Math.round(Math.max(...tops) - Math.min(...tops)) : 0,
          right: Math.round(Math.max(0, ...kids.map(e => e.getBoundingClientRect().right))), w: innerWidth,
          kids: kids.map(e => (e.getAttribute('aria-label') || e.textContent || '').trim().slice(0, 14))};`;
// a choice sheet (B1): its choices, their notes, Cancel
const CHOICES = `
  const s = [...document.querySelectorAll('.wd-sheet')].find(e => e.getClientRects().length);
  if (!s) return null;
  const ch = [...s.querySelectorAll('[data-wl-where]')];
  const cancel = [...s.querySelectorAll('.wd-sheet-acts button')].find(b => /^Cancel$/.test(b.textContent.trim()));
  // the row's content edge: its own padding is not where a button can end
  const actsEl = s.querySelector('.wd-sheet-acts'), ab = actsEl.getBoundingClientRect();
  const acts = {right: ab.right - parseFloat(getComputedStyle(actsEl).paddingRight)};
  const R = e => e.getBoundingClientRect();
  const notes = ch.map(b => { const id = b.getAttribute('aria-describedby'); const n = id && document.getElementById(id);
    if (!n) return 'none'; const a = R(b), x = R(n); return x.left >= a.left - 0.5 && x.right <= a.right + 0.5 && x.top >= a.top - 0.5 && x.bottom <= a.bottom + 0.5 ? 'inside' : 'outside'; });
  const one = document.createElement('button'); one.className = 'wd-btn'; one.textContent = 'Cancel';
  s.querySelector('.wd-sheet-acts').appendChild(one); const normal = R(one).height; one.remove();
  return {n: ch.length, widths: ch.map(b => Math.round(R(b).width)), notes,
          lefts: ch.map(b => Math.round(R(b).left)),
          cancel: cancel ? {h: Math.round(R(cancel).height), normal: Math.round(normal), below: R(cancel).top >= Math.max(...ch.map(b => R(b).bottom)) - 0.5,
                            end: Math.abs(R(cancel).right - acts.right) < 2} : null};`;

async function layout(engine, face) {
  console.log(`\n== ${engine}: A2 widths, A3 the study bar, B1 the choice sheet`);
  for (const w of [320, 360, 390, 412]) {
    await face.at(w);
    await face.go(B + '/words/?all');
    const inner = await face.js('return innerWidth;');
    await section(`${engine} ${w} px`, async () => {
      softEq(inner, w, `${engine}: the window is ${w} px wide`);
      for (const [name, path, ready] of PAGES) {
        await face.go(B + path);
        await face.until(shownJs(ready), `${name} at ${w} px`);
        const p = await laidOut(() => face.js(PAGE_IN), `${engine} ${w} px ${name}`);
        soft(p.wide <= p.client, `${engine} ${w} px ${name}: no wider than the screen (${p.wide} <= ${p.client})` + (p.widest.length ? ' ' + p.widest.join('; ') : ''));
        for (const [sname, open] of SHEETS[name] || []) {
          const did = await face.js(open);
          if (!did) throw Error(`FAIL: ${engine} ${w} px ${name}: could not open ${sname}`);
          await face.until(`return [...document.querySelectorAll('.wd-sheet, [role=dialog]')].some(e => e.getClientRects().length);`, sname);
          await laidOut(() => face.js(LAID), `${engine} ${w} px ${name}, ${sname}`);
          const s = await face.js(SHEET_IN);
          soft(s.open && !s.out.length && s.wide <= s.client, `${engine} ${w} px ${name}, ${sname}: inside the screen (${s.out.join(' ') || 'in'}; page ${s.wide} <= ${s.client})`);
          await face.js(CLOSE);
          await face.until(`return ![...document.querySelectorAll('.wd-sheet, .m-dsheet, [role=dialog]')].some(e => e.getClientRects().length);`, sname + ' closed');
        }
        if (name === 'study') {
          const bar = await face.js(BAR);
          await face.go(B + '/words/it-en/');
          await face.until(shownJs('[data-wd-levels-card]'), 'the pair again');
          const other = await face.js(BAR);
          soft(bar && bar.spread <= 6 && bar.h <= other.h + 4 && bar.right <= w,
                 `${engine} ${w} px: the study page's bar is one line, as tall as the pair page's (${bar && bar.h} px against ${other.h}; ` +
                 `its controls ${bar && bar.spread} px apart in height: ${bar && bar.kids.join(' | ')})`);
        }
      }
    });
  }
  // B1, with one partner: the forget sheet of a word's page, at a phone's width and a computer's
  await partners(1);
  for (const w of [390, 1280]) {
    await face.at(w);
    await section(`${engine} ${w} px B1`, async () => {
      await face.go(`${B}/words/it-en/word/${WORD}`);
      await face.until(shownJs('[data-wl-forget]'), 'the word page');
      await face.js(click('[data-wl-forget]'));
      await face.until(shownJs('.wd-sheet [data-wl-where]'), 'the forget sheet with a partner');
      await laidOut(() => face.js(LAID), `${engine} ${w} px B1: the forget sheet`);
      const c = await face.js(CHOICES);
      soft(c && c.n === 2 && Math.max(...c.widths) - Math.min(...c.widths) <= 1 && Math.max(...c.lefts) - Math.min(...c.lefts) <= 1,
             `${engine} ${w} px B1: the two choices one under the other, of one width (${c && c.widths.join(', ')}; left ${c && c.lefts.join(', ')})`);
      softEq(c.notes, ['inside', 'inside'], `${engine} ${w} px B1: each choice's note inside its own button`);
      soft(c.cancel && c.cancel.h <= c.cancel.normal + 1 && c.cancel.below && c.cancel.end,
             `${engine} ${w} px B1: Cancel apart at the foot, at the end, its normal height (${JSON.stringify(c.cancel)})`);
      if (SHOTS && engine === 'chromium') await face.shot(`${SHOTS}/b1-${engine}-${w}.png`);
      await face.js(CLOSE);
    });
  }
  await partners(0);
}
function playwrightFace(kind, opts) {
  let browser = null, page = null;
  return {
    async at(w) {
      browser = browser || await kind.launch(opts);
      if (page) await page.context().close();
      page = await (await browser.newContext({viewport: {width: w, height: 800}})).newPage();
      page.on('pageerror', e => errors.push('layout ' + e.message));
    },
    go: u => page.goto(u),
    js: s => page.evaluate(new Function(s)),
    async until(s, what) { await page.waitForFunction(new Function(s), null, {timeout: 20000}).catch(() => { throw Error('FAIL: timed out waiting for ' + what); }); },
    shot: p => page.screenshot({path: p}),
    close: () => browser && browser.close(),
  };
}
async function firefoxFace() {
  // Firefox keeps a window at least about 450 px wide: the page is drawn in an iframe exactly as wide as asked, in a
  // wide window, and every script runs in that frame (WebDriver's Switch To Frame)
  const ff = await firefoxLaunch();
  await ff.call('POST', '/window/rect', {width: 1400, height: 900});
  let W = 1280;
  return {
    async at(w) { W = w; },
    async go(u) {
      await ff.call('POST', '/frame', {id: null});
      await ff.go('about:blank');
      await ff.js(`document.body.style.margin = '0'; const f = document.createElement('iframe'); f.id = 'f';
        f.style.cssText = 'border:0;display:block;width:' + arguments[0] + 'px;height:800px'; f.src = arguments[1];
        document.body.appendChild(f); return true;`, W, u);
      const el = await ff.call('POST', '/element', {using: 'css selector', value: '#f'});
      await ff.call('POST', '/frame', {id: el});
      await ff.waitFor('return document.readyState === "complete" && location.href !== "about:blank";', 'the frame', 20000);
    },
    js: s => ff.js(s),
    until: (s, what) => ff.waitFor(s, what, 20000).catch(() => { throw Error('FAIL: timed out waiting for ' + what); }),
    shot: p => ff.shot(p),
    close: () => ff.quit(),
  };
}

/* ================================================================ the rest, in Chromium */
let browser = null;
async function pageOf(kind, path) {
  const phone = kind === 'phone';
  const ctx = await browser.newContext(phone ? {viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: ANDROID}
    : {viewport: {width: 1440, height: 900}});
  await ctx.addCookies([{name: 'parseh_mode', value: phone ? 'mobile' : 'browser', url: B}]);
  const page = await ctx.newPage();
  page.on('pageerror', e => errors.push(`${kind} ${path}: ${e.message}`));
  await page.goto(B + path);
  return page;
}
const shot = async (page, name, full = false) => { if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: full}); } };
const listReady = page => page.waitForFunction(() => document.querySelector('[data-wl-row]') && !document.querySelector('#wl-root[aria-busy]'), null, {timeout: 20000});
const pairReady = page => page.waitForFunction(() => document.querySelector('[data-wd-levels-card]') && document.querySelector('[data-wl-sets-card]'), null, {timeout: 20000});
const sheetText = page => page.$eval('.wd-sheet', s => s.textContent.replace(/\s+/g, ' '));

async function a4() {
  console.log('\nA4: the sheets\' words');
  for (const n of [1, 2, 3]) {
    await partners(n);
    const others = n === 1 ? 'Pixel 8' : 'The other devices';
    const page = await pageOf('computer', `/words/it-en/word/${WORD}`);
    await page.click('[data-wl-forget]');
    await page.waitForSelector('.wd-sheet [data-wl-where=here]');
    const t = await sheetText(page);
    soft(t.includes(`${others} ${n === 1 ? 'keeps' : 'keep'} it; it comes back here when you study it there.`),
           `${n} partner${n > 1 ? 's' : ''}, forget: "${others} ${n === 1 ? 'keeps' : 'keep'} it; …" -- ${t.slice(0, 400)}`);
    await page.keyboard.press('Escape');
    await page.goto(B + '/words/it-en/');
    await pairReady(page);
    await page.evaluate(() => { const d = document.querySelector('details.wd-settings'); if (d) d.open = true; });
    await page.click('[data-wd-reset]');
    await page.waitForSelector('.wd-sheet [data-wl-where=here]');
    const r = await sheetText(page);
    soft(r.includes(`${others} ${n === 1 ? 'keeps' : 'keep'} ${n === 1 ? 'its' : 'their'} progress`),
           `${n} partner${n > 1 ? 's' : ''}, reset: "${others} ${n === 1 ? 'keeps its' : 'keep their'} progress" -- ${r.slice(0, 500)}`);
    await page.keyboard.press('Escape');
    await page.context().close();
  }
  for (const n of [1, 2, 3]) {
    await partners(n);
    const others = n === 1 ? 'Pixel 8' : 'The other devices';
    const page = await pageOf('computer', '/words/it-en/');
    await pairReady(page);
    // the set's Delete…: in its More… sheet (D4), or on its row as before
    const more = page.locator(`[data-wl-set="${MADE.sets[0]}"] [data-wl-set-more]`);
    if (await more.count()) { await more.click(); await page.click('.wd-sheet [data-wl-set-delete]'); }
    else await page.click(`[data-wl-set="${MADE.sets[0]}"] [data-wl-set-delete]`);
    await page.waitForSelector('.wd-sheet [data-wl-where=here]');
    const d = await sheetText(page);
    soft(d.includes(`${others} ${n === 1 ? 'keeps' : 'keep'} the set`),
           `${n} partner${n > 1 ? 's' : ''}, delete a set: "${others} ${n === 1 ? 'keeps' : 'keep'} the set" -- ${d.slice(0, 400)}`);
    if (n === 2) await shot(page, 'a4-delete-set-2-partners');
    await page.context().close();
  }
  await partners(0);
  for (const [key, said] of [[MADE.one, 'its answer and its schedule go.'], [MADE.five, 'its 5 answers and its schedule go.']]) {
    const page = await pageOf('computer', `/words/it-en/word/${key}`);
    await page.click('[data-wl-forget]');
    await page.waitForSelector('.wd-sheet [data-wl-where]');
    const t = await sheetText(page);
    soft(t.includes(said), `forget ${key}: "${said}" -- ${t.slice(0, 200)}`);
    await page.context().close();
  }
  // set names: in quotes in running text, "sets:" in the list
  const page = await pageOf('computer', `/words/it-en/word/${WORD}`);
  await page.waitForSelector('[data-wl-set-open]');
  await page.click('[data-wl-set-open]');
  await page.waitForSelector('[data-wl-set-sheet]');
  const t = await sheetText(page);
  soft(t.includes(`${WORD} is in “In the kitchen” and “Colours and shapes for the weekend trip to the sea”.`) ||
         t.includes(`${WORD} is in “Colours and shapes for the weekend trip to the sea” and “In the kitchen”.`),
         `the add-to-set sheet names the sets in quotes -- ${t.slice(0, 200)}`);
  await page.goto(`${B}/words/it-en/list?q=${WORD}`);
  await listReady(page);
  await page.fill('[data-wl-q]', WORD);
  await page.waitForFunction(w => document.querySelectorAll('[data-wl-row]').length === 1 && document.querySelector('[data-wl-row]').textContent.includes(w), WORD);
  const far = await page.$eval('[data-wl-row] .wl-far', e => e.textContent);
  soft(/ · sets: (In the kitchen, Colours and shapes for the weekend trip to the sea|Colours and shapes for the weekend trip to the sea, In the kitchen)$/.test(far),
         `Your words: "· sets: …", never "in In the kitchen" -- ${far}`);
  await page.context().close();
}

async function b2() {
  console.log('\nB2: Forgotten recently, from the top of the list');
  const page = await pageOf('computer', '/words/it-en/list');
  await listReady(page);
  const line = page.locator('[data-wl-forgotten-line]');
  soft(await line.count() && /^1 word forgotten recently · Show (it|them)$/.test((await line.textContent()).trim().replace(/\s+/g, ' ')),
         'a line under the counts: "1 word forgotten recently · Show it" -- ' + (await line.count() ? await line.textContent() : 'none'));
  const opts = await page.$$eval('select[data-wl-stage] option', os => os.map(o => o.textContent));
  soft(opts.includes('Forgotten recently'), 'How far offers "Forgotten recently": ' + opts.join(', '));
  await page.click('[data-wl-forgotten-line] button');
  await page.waitForFunction(() => { const s = document.querySelector('[data-wl-forgotten]'); if (!s || s.hidden) return false;
    const r = s.getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight - 40; }, null, {timeout: 8000});
  softEq(await page.$eval('select[data-wl-stage]', s => s.value), 'forgotten', '"Show it" chooses How far: Forgotten recently');
  soft(await page.$eval('[data-wl-forgotten]', s => s.textContent.includes('parola030')), 'and the forgotten word is in view, with no row to scroll past');
  await shot(page, 'b2-forgotten');
  await page.selectOption('select[data-wl-stage]', '');
  await listReady(page);
  soft(await page.locator('[data-wl-row]').count() >= 50, 'Every stage again: the rows are back');
  await page.context().close();
}

async function c12h5() {
  console.log('\nC1, C2, H5: Your words\' table');
  const page = await pageOf('computer', '/words/it-en/list');
  await listReady(page);
  await page.evaluate(() => scrollTo(0, 1600));
  await pageLaid(page, 'C1: Your words scrolled');
  const c1 = await page.evaluate(() => {
    const bar = document.querySelector('.wl-bar').getBoundingClientRect(), th = document.querySelector('[data-wl-table] thead th').getBoundingClientRect();
    return {bar: Math.round(bar.bottom), th: Math.round(th.top), seen: th.bottom > 0 && th.top >= 0};
  });
  soft(c1.seen && c1.th >= c1.bar - 1 && c1.th <= c1.bar + 12, `C1: scrolled, the headers stay under the bar (${JSON.stringify(c1)})`);
  await shot(page, 'c1-headers-scrolled');
  await page.evaluate(() => scrollTo(0, 0));
  const c2 = await page.evaluate(() => {
    const out = [];
    for (const tr of [...document.querySelectorAll('[data-wl-table] tbody tr')].slice(0, 12)) {
      const w = tr.querySelector('.wl-word a, .wl-word'), b = tr.querySelector('td:last-child .wd-btn');
      if (!w || !b) continue;
      const r = document.createRange(); r.selectNodeContents(w); const a = r.getClientRects()[0];
      const r2 = document.createRange(); r2.selectNodeContents(b); const c = r2.getClientRects()[0];
      out.push(Math.round(Math.abs(a.bottom - c.bottom)));
    }
    return out;
  });
  soft(c2.length && Math.max(...c2) <= 3, `C2: a row's word and its buttons' words on one line (${c2.join(', ')} px apart)`);
  for (const kind of ['computer', 'phone']) {
    const p = kind === 'phone' ? await pageOf('phone', '/words/it-en/list') : page;
    if (kind === 'phone') await listReady(p);
    const h5 = await p.evaluate(() => {
      const accent = (() => { const p = document.createElement('span'); p.style.color = 'var(--accent, #be3455)'; document.body.appendChild(p); const c = getComputedStyle(p).color; p.remove(); return c; })();
      const rows = [...document.querySelectorAll('[data-wl-row]')].filter(r => /today|overdue/.test(r.textContent)).slice(0, 5);
      return {accent, rows: rows.map(r => [...r.querySelectorAll('*')].filter(e => e.children.length === 0 && e.textContent.trim() &&
        !e.closest('button, .wl-word, .wl-w') && getComputedStyle(e).color === accent).map(e => e.className || e.tagName))};
    });
    soft(h5.rows.length && h5.rows.every(x => x.length === 1 && /wl-due/.test(x[0])),
           `H5 ${kind}: a due word's row has one coloured thing, its time (${JSON.stringify(h5.rows.slice(0, 3))})`);
    if (kind === 'phone') { await shot(p, 'h5-phone-rows'); await p.context().close(); }
  }
  await page.context().close();
}

async function pair() {
  console.log('\nD1-D6, X2: the pair\'s page');
  // the pack's state: a pack behind for a reason other than its sentences (since a0.8.5's rules 5 the fixture's, built
  // by older rules) has Build it again back beside "Get the sentences again…" (X2 mended, the coordinator), filled as a
  // behind pack's build is (D2: "building is filled ... for a pack that is behind")
  const ps = (await (await fetch(B + '/words/api/state?code=it&gloss=en')).json()).pack;
  const behindOther = ps.state === 'behind' && ps.action === 'build' && !/^the sentences\b/i.test(ps.why || '');
  console.log(`   (the pack: ${ps.state}${ps.why ? ', ' + ps.why : ''})`);
  for (const kind of ['computer', 'phone']) {
    const page = await pageOf(kind, '/words/it-en/');
    await pairReady(page);
    await pageLaid(page, `D ${kind}: the pair page`);
    const d = await page.evaluate(() => {
      const top = s => { const e = document.querySelector(s); return e ? Math.round(e.getBoundingClientRect().top + scrollY) : null; };
      const study = document.querySelector('[data-study]');
      const fill = getComputedStyle(study).backgroundColor;
      const filled = [...document.querySelectorAll('main a, main button')].filter(e => e.getClientRects().length && getComputedStyle(e).backgroundColor === fill)
        .map(e => e.textContent.trim().slice(0, 30));
      const fold = s => { const e = document.querySelector(s); return e ? {open: e.open, summary: e.querySelector('summary').textContent.replace(/\s+/g, ' ').trim()} : null; };
      const pack = document.querySelector('[data-status]');
      const del = document.querySelector('[data-wd-pack-delete]'), setDel = null;
      const grp = del && del.parentElement;
      const h1 = document.querySelector('main h1');
      return {order: {study: top('.wd-studycard'), mine: top('[data-wl-mine]'), levels: top('[data-wd-levels-card]'), chooser: top('.wd-chooser, [data-chooser]')},
              filled, sources: fold('[data-wd-sources]'), machine: fold('[data-wd-machine-card]'),
              del: del ? {danger: del.classList.contains('wl-danger') && getComputedStyle(del).backgroundColor !== fill, last: grp.lastElementChild === del,
                          oneLine: [...grp.children].filter(e => e.getClientRects().length).every(e => Math.abs(e.getBoundingClientRect().top - del.getBoundingClientRect().top) < 3)} : null,
              getAgain: !!pack.querySelector('[data-get-again], [data-get-again-failed]'), build: !!pack.querySelector('[data-wd-build]'),
              buildToo: /builds the practice pack again|builds it again/i.test(pack.textContent),
              h1: h1.textContent.replace(/\s+/g, ' ').trim(), h1case: getComputedStyle(h1).textTransform,
              sets: [...document.querySelectorAll('[data-wl-setrow], .wl-setrow')].map(li => ({
                link: !!li.querySelector('a.wl-set-name[href*="list?topic="]'),
                buttons: [...li.querySelectorAll('.wd-btn')].filter(e => e.getClientRects().length).map(e => e.textContent.trim()),
                // ONE SHAPE: a long name may take two lines, but the buttons stand alike in every row -- side by
                // side, of one height, ending where the row ends
                shape: (() => { const bs = [...li.querySelectorAll('.wd-btn')].filter(e => e.getClientRects().length).map(e => e.getBoundingClientRect());
                                const r = li.getBoundingClientRect();
                                return bs.length ? [new Set(bs.map(b => Math.round(b.top))).size, new Set(bs.map(b => Math.round(b.height))).size,
                                                    Math.round(r.right - bs[bs.length - 1].right), Math.round(bs[0].height)].join(',') : ''; })()}))};
    });
    soft(d.order.study < d.order.mine && d.order.mine < d.order.levels, `D1 ${kind}: Study, then Your words and sets, then Levels (${JSON.stringify(d.order)})`);
    softEq(d.filled, behindOther ? ['Study', 'Build it again'] : ['Study'],
       `D2 ${kind}: one filled button on the page${behindOther ? ', and the build of a pack that is behind' : ''}`);
    soft(d.sources && !d.sources.open && d.machine && !d.machine.open, `D3 ${kind}: the explanation cards folded (${JSON.stringify([d.sources, d.machine])})`);
    soft(/ · Get the frequency list/.test(d.sources.summary), `D3 ${kind}: the folded card says what it offers: ${d.sources.summary}`);
    soft(d.sets.length === 2 && d.sets.every(s => s.link && JSON.stringify(s.buttons) === JSON.stringify(['Study', 'Cram…', 'More…'])) && d.sets[0].shape === d.sets[1].shape && /^1,1,/.test(d.sets[0].shape),
           `D4 ${kind}: each set's row: its name the link to its words, Study, Cram… and More…, one shape (${JSON.stringify(d.sets)})`);
    soft(d.del && d.del.danger && d.del.last && d.del.oneLine, `D5 ${kind}: Delete the practice pack… in the danger style, last in its group, on its line (${JSON.stringify(d.del)})`);
    softEq([d.h1.toLowerCase(), d.h1case], ['words · italiano (italian)', 'uppercase'], `D6 ${kind}: the title, "WORDS · ITALIANO (ITALIAN)"`);
    soft(d.getAgain && d.build === behindOther && d.buildToo, `X2 ${kind}: Get the sentences again…, ${behindOther ? 'with Build it again beside it (behind for another reason)' : 'not Build it again beside it'}, and a line that it builds the pack again (${JSON.stringify([d.getAgain, d.build, d.buildToo])})`);
    await shot(page, `pair-${kind}`, true);
    // D4: More… opens Rename… and Delete…
    await page.click(`[data-wl-set="${MADE.sets[1]}"] [data-wl-set-more]`);
    await page.waitForSelector('.wd-sheet [data-wl-set-rename]');
    softEq(await page.$$eval('.wd-sheet .wd-sheet-acts button', bs => bs.map(b => b.textContent.trim())), ['Rename…', 'Delete…', 'Cancel'],
       `D4 ${kind}: More… holds Rename… and Delete…`);
    await page.context().close();
  }
}

async function wordPage() {
  console.log('\nE1-E4, F1, F2: a word\'s page');
  for (const kind of ['computer', 'phone']) {
    const page = await pageOf(kind, `/words/it-en/word/${WORD}`);
    await page.waitForSelector('[data-wl-sets] [data-wl-set-open]');
    const e = await page.evaluate(() => {
      const R = x => x.getBoundingClientRect();
      const main = document.querySelector('main');
      const f = document.querySelector('[data-wl-forget]:not([data-unit])');
      const topics = [...main.querySelectorAll('h2')].find(h => /Topics/.test(h.textContent));
      const f1 = document.querySelector('[data-wd-form1]') || [...main.querySelectorAll('button')].find(b => /choose this word|type it/i.test(b.textContent));
      const line = f1 && f1.closest('[data-wd-form1-line]');
      const sentence = line && line.querySelector('[data-wd-form1-say]');
      let sTop = null; if (sentence) { const r = document.createRange(); r.selectNodeContents(sentence); const q = r.getClientRects(); sTop = q[q.length - 1].bottom; }
      const rows = [...document.querySelectorAll('[data-wl-in-set]')];
      const add = document.querySelector('[data-wl-set-open]');
      const h1 = document.querySelector('main h1'), word = h1.querySelector('[lang]:not(a)') || h1.lastElementChild;
      const back = [...document.querySelectorAll('a.wd-back, .wd-back')].find(x => x.getClientRects().length);
      return {forgetLast: !!f && !!topics && R(f).top > R(topics).top && f.classList.contains('wl-danger'),
              form1: f1 && sTop != null ? R(f1).top >= sTop - 1 : null,
              sets: rows.map(r => Math.round(R(r).top)), addBelow: rows.length ? R(add).top >= Math.max(...rows.map(r => R(r).bottom)) - 1 : null,
              removes: rows.map(r => (r.querySelector('[data-wl-set-remove]') || {}).textContent),
              iso: (main.textContent.match(/\b\d{4}-\d{2}-\d{2}\b/) || [null])[0],
              wordCase: getComputedStyle(word).textTransform, h1h: Math.round(R(h1).height),
              h1line: parseFloat(getComputedStyle(h1).lineHeight) || parseFloat(getComputedStyle(h1).fontSize) * 1.25,
              back: back ? [back.textContent.trim(), back.getAttribute('href')] : null};
    });
    soft(e.forgetLast, `E1 ${kind}: Forget this word at the foot, after Topics, in the danger style`);
    soft(e.form1 === true, `E2 ${kind}: the typing choice's button on its own line under its sentence (${e.form1})`);
    soft(e.sets.length === 2 && e.sets[1] > e.sets[0] && e.addBelow && e.removes.every(x => x === 'Remove'),
           `E3 ${kind}: one set a line, each with "Remove", then Add to a set… on its own line (${JSON.stringify([e.sets, e.addBelow, e.removes])})`);
    softEq(e.iso, null, `E4 ${kind}: no date written 2026-12-16 on the word's page`);
    softEq(e.wordCase, 'none', `F1 ${kind}: the word in the heading keeps its case`);
    if (kind === 'phone') soft(e.h1h <= 2 * e.h1line + 2, `F1 phone: the heading holds on two short lines at most (${e.h1h} px, a line ${e.h1line})`);
    softEq(e.back, ['← Italian', '/words/it-en/'], `F2 ${kind}: a way back to the pair on a word's page opened directly`);
    await shot(page, `word-${kind}`, true);
    // F2 from Your words: "← Your words"; and on Your words "← Italian"
    await page.goto(B + '/words/it-en/list');
    await listReady(page);
    const lb = await page.evaluate(() => { const b = [...document.querySelectorAll('.wd-back')].find(x => x.getClientRects().length); return b ? [b.textContent.trim(), b.getAttribute('href')] : null; });
    softEq(lb, ['← Italian', '/words/it-en/'], `F2 ${kind}: Your words has "← Italian"`);
    await page.click(`[data-wl-row] a[href*="/word/"]`);
    await page.waitForSelector('[data-wl-sets]');
    const wb = await page.evaluate(() => { const b = [...document.querySelectorAll('.wd-back')].find(x => x.getClientRects().length); return b ? [b.textContent.trim(), b.getAttribute('href')] : null; });
    softEq(wb, ['← Your words', '/words/it-en/list'], `F2 ${kind}: a word opened from Your words goes back to it`);
    await page.context().close();
  }
}

async function studyPage() {
  console.log('\nG1-G3, E4: the study page after an answer');
  for (const kind of ['computer', 'phone']) {
    const page = await pageOf(kind, '/words/it-en/study');
    let seen = 0;
    for (let k = 0; k < 12 && seen < 1; k++) {
      await page.waitForFunction(() => document.querySelector('#study-stage .exercise') || !document.querySelector('#study-done').hidden, null, {timeout: 20000});
      const sub = await page.evaluate(() => { const e = document.querySelector('#study-stage .exercise'); return e && e.dataset.subtype; });
      const blank = page.locator('#study-stage .ex-blank[data-answer]');
      if (sub === 'fill-blanks' && await blank.count() === 1 && await page.locator('#study-stage .ex-bank .ex-item').count()) {
        const note = await page.evaluate(() => (document.querySelector('#study-stage .footnotes, #study-stage .fncloud') || {}).textContent || '');
        softEq((note.match(/\b\d{4}-\d{2}-\d{2}\b/) || [null])[0], null, `E4 ${kind}: the study page's Note writes no date as 2026-12-15`);
        const ans = await blank.getAttribute('data-answer');
        const right = (await page.locator(`#study-stage .ex-item[data-item="${ans}"]`).textContent()).trim();
        await blank.click();
        await page.locator(`.ex-cloud [data-pick]:not([data-pick="${ans}"])`).first().click();
        await page.click('#btn-check');
        await page.waitForSelector('#study-result:not([hidden])');
        await pageLaid(page, `G1 ${kind}: the answer`);
        const g = await page.evaluate(([right, ans]) => {
          const b = document.querySelector('#study-stage .ex-blank[data-answer]');
          const res = document.querySelector('#study-result');
          const items = [...document.querySelectorAll('#study-stage .ex-bank .ex-item')];
          const rr = document.createRange(); rr.selectNodeContents(res);
          // lines: the rectangles' vertical middles, those within 8 px of each other one line (an inline-block's box
          // starts a few pixels above or below the text beside it)
          const mids = [...rr.getClientRects()].filter(x => x.width > 1).map(x => (x.top + x.bottom) / 2).sort((a, b) => a - b);
          const lines = mids.filter((m, i) => i === 0 || m - mids[i - 1] > 8).length;
          return {blank: b.textContent.trim(), blankRight: b.classList.contains('wd-blank-right') && !b.classList.contains('answer-wrong'),
                  wrongMarked: items.filter(i => i.classList.contains('wd-item-wrong')).length, rightMarked: items.filter(i => i.classList.contains('wd-item-right') && i.dataset.item === ans).length,
                  lines, said: res.textContent.replace(/\s+/g, ' ').trim()};
        }, [right, ans]);
        softEq([g.blank, g.blankRight], [right, true], `G1 ${kind}: after a wrong choice the blank holds the right word, marked right`);
        softEq([g.wrongMarked, g.rightMarked], [1, 1], `G1 ${kind}: in the bank the chosen word is marked wrong, the right one right`);
        soft(g.lines === 1, `G1 ${kind}: "Not quite. The answer: …" on one line (${g.lines} lines: ${g.said})`);
        const fonts = await page.evaluate(() => {
          const f = e => e ? getComputedStyle(e).fontFamily : null;
          return {copy: f(document.querySelector('[data-wd-copy]')), next: f(document.querySelector('#btn-next')), over: f(document.querySelector('#btn-override'))};
        });
        soft(fonts.copy && fonts.copy === fonts.next && fonts.next === fonts.over, `G2 ${kind}: one type for every control (${JSON.stringify(fonts)})`);
        const none = await page.evaluate(() => { const n = document.querySelector('[data-wd-live-none]'); return n ? getComputedStyle(n).textAlign : 'absent'; });
        soft(none !== 'justify', `G3 ${kind}: the "No translator" line is never justified (${none})`);
        await shot(page, `g1-${kind}`, true);
        seen++;
      } else {
        // not the exercise asked for: Skip it
        const skip = page.locator('#btn-skip');
        if (!(await skip.isVisible())) break;
        // the next exercise drawn in place of the skipped one
        const stage = () => page.evaluate(() => (document.querySelector('#study-stage') || {}).innerHTML);
        const was = await stage();
        await skip.click();
        await until(async () => (await stage()) !== was, `G ${kind}: the next exercise after Skip`, {ms: 15000});
        await pageLaid(page, `G ${kind}: the next exercise`);
      }
    }
    soft(seen === 1, `G1 ${kind}: a "choose the missing word" exercise was met`);
    await page.context().close();
  }
}

async function x3() {
  console.log('\nX3: a set deleted elsewhere already');
  const made = await post('/words/api/set-make', {code: 'it', gloss: 'en', name: 'Gone already'});
  const page = await pageOf('computer', '/words/it-en/');
  await pairReady(page);
  await page.waitForSelector(`[data-wl-set="${made.id}"]`);
  // the sync deletes it behind the page's back
  const gone = await post('/words/api/set-delete', {code: 'it', gloss: 'en', id: made.id, where: 'everywhere'});
  softEq(gone.ok, true, 'deleted by "another device"');
  const again = await (await fetch(B + '/words/api/set-delete', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({code: 'it', gloss: 'en', id: made.id, where: 'everywhere'})})).json().catch(() => ({}));
  soft(again.ok === true && again.gone === true && typeof again.said === 'string' && /already deleted/.test(again.said),
         'the door answers {ok, gone, said} for a set already gone: ' + JSON.stringify(again));
  const plan = await get(`/words/api/set-plan?code=it&gloss=en&id=${made.id}`);
  soft(plan.ok === true && plan.gone === true && /already deleted/.test(plan.said || ''), 'and its plan too: ' + JSON.stringify(plan));
  await page.click(`[data-wl-set="${made.id}"] [data-wl-set-more]`);
  await page.click('.wd-sheet [data-wl-set-delete]');
  await page.waitForFunction(id => !document.querySelector(`[data-wl-set="${id}"]`), made.id, {timeout: 8000});
  const toast = await page.$eval('.wd-toast', t => [t.textContent, t.classList.contains('wd-bad')]);
  soft(/already deleted/.test(toast[0]) && !toast[1], 'the page says it was already deleted, as news, not an error: ' + toast[0]);
  await page.context().close();
}

const asked = (Deno.env.get('ENGINES') || '').split(',').filter(Boolean);
const wk = (() => { try { return [...Deno.readDirSync(Deno.env.get('PLAYWRIGHT_BROWSERS_PATH') || '/nonexistent')].some(e => /^webkit-/.test(e.name)); } catch (_) { return false; } })();
const engines = asked.length ? asked : ['chromium', 'firefox'].concat(wk ? ['webkit'] : []);
if (!engines.includes('webkit')) console.log('webkit: not run here (no Playwright WebKit under PLAYWRIGHT_BROWSERS_PATH)');   // listed: tests/notrun.json
try {
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
  if (want('a4')) await section('A4', a4);
  if (want('b2')) await section('B2', b2);
  if (want('c')) await section('C1 C2 H5', c12h5);
  if (want('d')) await section('D', pair);
  if (want('e')) await section('E F', wordPage);
  if (want('g')) await section('G', studyPage);
  if (want('x3')) await section('X3', x3);
  if (want('layout')) for (const engine of engines) {
    const face = engine === 'firefox' ? await firefoxFace()
      : engine === 'webkit' ? playwrightFace(webkit, {headless: true})
      : playwrightFace(chromium, {executablePath: Deno.env.get('CHROME_BIN'), headless: true});
    try { await layout(engine, face); } finally { await face.close(); }
  }
} finally {
  if (browser) await browser.close();
  await hub.stop();
}
console.log('\n== nothing went wrong');
await section('end', async () => {
  softEq(errors, [], 'no page threw');
  const said = hub.log();
  soft(!/Traceback/.test(said), 'the server printed no traceback' + (/Traceback/.test(said) ? ': ' + said.slice(said.indexOf('Traceback'), said.indexOf('Traceback') + 800) : ''));
  softEq((await run(['-c', OWN])).out, configBefore, 'the checkout\'s config/ is as it was');
});
console.log(`\nwords_ui_review: the layout part in ${engines.join(', ')}`);
T.done();
