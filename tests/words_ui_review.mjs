// SPDX-License-Identifier: GPL-3.0-or-later
import { webkit } from 'npm:playwright-core@1.52.0';
import { launch as firefoxLaunch, noFirefox } from './lib/firefox_webdriver.mjs';
import { checks, skip, still } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_ui_review.mjs
//      ENGINES=firefox,webkit (default: firefox, and webkit where PLAYWRIGHT_BROWSERS_PATH holds Playwright's WebKit --
//      the line says so when it does not); WORDS_SHOTS=<dir> keeps pictures
//
// THE LAYOUT OF THE WORDS PAGES IN FIREFOX AND WEBKIT (a0.8.5, the UI review, corrected), on the REAL hub over
// tests/words_list_harness.py's tree, with two sets of long names, one word forgotten and a made-up partner device.
// Measured on what is drawn.  The same in Chromium, and the review's other findings: tests/smart/page/words-look.mjs.
//   A2  no Words page, and no sheet open on one, is wider than the screen at 320, 360, 390 and 412 px
//   A3  the study page's bar is one line, as tall as the other pages' bar, from 320 px up
//   B1  a choice sheet: one column of same-width choices, each with its note inside; Cancel apart, its normal height
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const asked = (Deno.env.get('ENGINES') || '').split(',').filter(Boolean);
const wk = (() => { try { return [...Deno.readDirSync(Deno.env.get('PLAYWRIGHT_BROWSERS_PATH') || '/nonexistent')].some(e => /^webkit-/.test(e.name)); } catch (_) { return false; } })();
const engines = asked.length ? asked : (noFirefox() ? [] : ['firefox']).concat(wk ? ['webkit'] : []);
if (!engines.length) skip(noFirefox() + '; and no Playwright WebKit');

const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
let TMP = '';   // the launcher's tree, once built
const td = new TextDecoder();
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
// one word forgotten (B2)
await post('/words/api/forget', {code: 'it', gloss: 'en', key: 'parola030', where: 'everywhere'});
const WORD = MADE.in_sets;          // a studied word in both sets

/* ================================================================ the layout */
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
      if (SHOTS) await face.shot(`${SHOTS}/b1-${engine}-${w}.png`);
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

if (!engines.includes('webkit')) console.log('webkit: not run here (no Playwright WebKit under PLAYWRIGHT_BROWSERS_PATH)');   // listed: tests/notrun.json
try {
  for (const engine of engines) {
    const face = engine === 'firefox' ? await firefoxFace()
      : playwrightFace(webkit, {headless: true});
    try { await layout(engine, face); } finally { await face.close(); }
  }
} finally {
  await hub.stop();
}
console.log('\n== nothing went wrong');
await section('end', async () => {
  softEq(errors, [], 'no page threw');
  const said = hub.log();
  soft(!/Traceback/.test(said), 'the server printed no traceback' + (/Traceback/.test(said) ? ': ' + said.slice(said.indexOf('Traceback'), said.indexOf('Traceback') + 800) : ''));
  softEq((await run(['-c', OWN])).out, configBefore, 'the checkout\'s config/ is as it was');
});
console.log(`\nwords_ui_review: the layout in ${engines.join(', ')}`);
T.done();
