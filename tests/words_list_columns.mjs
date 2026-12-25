// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium, webkit } from 'npm:playwright-core@1.52.0';
import { launch as firefoxLaunch } from './lib/firefox_webdriver.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_list_columns.mjs
//      ENGINES=chromium,firefox,webkit  (default: chromium and firefox; webkit too where PLAYWRIGHT_BROWSERS_PATH
//      holds Playwright's WebKit -- the line says so when it does not)
//      WORDS_SHOTS=<dir> saves a picture of each engine at 1440 px
//
// a0.8.5 (TODOs/PROMPT-a0.8.5-words-your-words.md, A): YOUR WORDS' COLUMNS HOLD THEIR TEXT.  The owner's picture:
// on a window wider than 1000 px, "learning · last asked: type the missing word" was drawn over "today (overdue)" in
// Comes back (the cells did not wrap above 1000 px, and the table's layout is fixed).  Here the real hub
// (tests/words_list_harness.py) with the LONGEST texts there are: every studied word last asked "A card: the word or
// its meaning" and in two sets with long names, so How far reads "young · last asked: a card: the word or its meaning
// · sets: <set>, <set>"; words added and waiting ("next session", "not yet"); overdue words; and the Persian pair, which
// has the Sound column.  At 1001, 1280, 1440 and 1920 px, in each engine, WHAT IS DRAWN is measured: each cell's
// text rectangles (Range.getClientRects) against its own cell's rectangle.  A CSS property is not evidence.
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-words-columns-'});
const td = new TextDecoder();
let passed = 0;
const failures = [];
const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); passed++; console.log('  ok', m); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function run(args) {
  const o = await new Deno.Command(PY, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
function freePort() { const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const p = l.addr.port; l.close(); return p; }
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const configBefore = (await run(['-c', OWN])).out;

const built = await run(['tests/words_list_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
// the longest texts: every studied word last asked by the longest form's name, and in two sets with long names
const LONGEST = String.raw`
import glob, json, os, sys
sys.path.insert(0, 'lib')
import wordstore
wordstore.WORDS_DIR = os.path.join(sys.argv[1], 'words')
for code in ('it', 'fa'):
    d = wordstore.pair_dir(code, 'en')
    a = wordstore.make_set(code, 'en', 'Things to say at the market on a Saturday')['id']
    b = wordstore.make_set(code, 'en', 'Words from the first chapter of the book')['id']
    for f in sorted(glob.glob(os.path.join(d, 'schedule', '*.json'))):
        j = json.load(open(f, encoding='utf-8'))
        if not j.get('history'):
            continue
        for h in j['history']:
            h['form'] = 6
        wordstore._write_json(f, j)
        for sid in (a, b):
            wordstore.put_in_set(code, 'en', sid, j['head'])
`;
const longest = await run(['-c', LONGEST, TMP]);
if (longest.code) throw Error('the longest texts could not be made:\n' + longest.err);

const log = [];
const PORT = freePort();
const hub = new Deno.Command(PY, {args: ['tests/words_list_harness.py', 'serve', TMP, String(PORT)], cwd: root,
                                  stdout: 'piped', stderr: 'piped'}).spawn();
(async () => { for await (const c of hub.stdout.pipeThrough(new TextDecoderStream())) log.push(c); })();
(async () => { for await (const c of hub.stderr.pipeThrough(new TextDecoderStream())) log.push(c); })();
const B = `http://127.0.0.1:${PORT}`;
for (const t = Date.now();;) {
  try { const r = await fetch(B + '/__activity'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
  if (Date.now() - t > 90000) throw Error('the hub did not start:\n' + log.join(''));
  await sleep(250);
}

// run in the page (a function body: WebDriver's execute takes one): every cell's text against its own cell
const READY = `return !!document.querySelector('[data-wl-table] tbody tr') && !document.querySelector('#wl-root[aria-busy]');`;
const MEASURE = `
  const out = [], seen = {};
  const rows = [...document.querySelectorAll('[data-wl-table] tbody tr')];
  for (const tr of rows) for (const td of tr.cells) {
    const b = td.getBoundingClientRect();
    const r = document.createRange();
    r.selectNodeContents(td);
    for (const q of r.getClientRects()) {
      if (q.width < 0.5 || q.height < 0.5) continue;
      const over = Math.max(b.left - q.left, q.right - b.right, b.top - q.top, q.bottom - b.bottom);
      if (over > 0.5) { out.push(td.className + ' «' + td.textContent.slice(0, 70) + '» by ' + Math.round(over) + ' px'); break; }
    }
  }
  const text = rows.map(tr => tr.textContent).join('\\n');
  return {rows: rows.length, out, width: innerWidth, sound: !!document.querySelector('th.wl-c-sound'),
          long: text.split('\\n').some(t => /last asked: a card: the word or its meaning · sets: /.test(t) &&
                t.includes('Things to say at the market on a Saturday') && t.includes('Words from the first chapter of the book')),
          far: [...document.querySelectorAll('[data-wl-table] .wl-far')].slice(0, 3).map(x => x.textContent),
          overdue: /today \\(overdue\\)/.test(text), next: /next session/.test(text), notyet: /not yet/.test(text)};`;
const WIDTHS = [1001, 1280, 1440, 1920];
const PAIRS = [['it-en', '/words/it-en/list'], ['fa-en', '/words/fa-en/list']];

async function check(engine, page, width) {
  for (const [pair, path] of PAIRS) {
    const name = `${engine} ${width} px ${pair}`;
    try {
      await page.go(B + path);
      await page.until(READY, name + ': the table');
      await sleep(200);
      const m = await page.js(MEASURE);
      assert(m.width === width, `${name}: the window is ${m.width} px wide`);
      assert(m.long && (pair === 'fa-en' || (m.overdue && m.next && m.notyet)),
             `${name}: the longest texts are there (How far's longest${pair === 'it-en' ? ', "today (overdue)", "next session", "not yet"' : ''})` + (m.long ? '' : ': ' + JSON.stringify(m.far)));
      if (pair === 'fa-en') assert(m.sound, `${name}: with the Sound column`);
      if (SHOTS && width === 1440 && pair === 'it-en') { await Deno.mkdir(SHOTS, {recursive: true});
        // the first row whose How far is the longest, at the top: what the owner's picture showed
        await page.js(`const r = [...document.querySelectorAll('[data-wl-table] tbody tr')].find(tr => /last asked/.test(tr.textContent));
                       if (r) { r.scrollIntoView({block: 'start'}); scrollBy(0, -120); } return true;`);
        await sleep(200);
        await page.shot(`${SHOTS}/columns-${engine}-1440.png`); }
      assert(!m.out.length, `${name}: every cell's text inside its own cell, ${m.rows} rows` +
                            (m.out.length ? ` -- ${m.out.length} not:\n       ` + m.out.slice(0, 6).join('\n       ') : ''));
    } catch (e) {
      failures.push(String(e.message || e).split('\n').slice(0, 8).join('\n'));
      console.log('  !! ' + String(e.message || e).split('\n').slice(0, 8).join('\n     '));
    }
  }
}
// the three engines behind one small face: go, until, js, shot, at(width)
async function playwrightFace(kind, opts) {
  const browser = await kind.launch(opts);
  let page = null;
  return {
    async at(w) { if (page) await page.context().close(); page = await (await browser.newContext({viewport: {width: w, height: 900}})).newPage(); },
    go: u => page.goto(u),
    js: s => page.evaluate(new Function(s)),
    async until(s, what) { await page.waitForFunction(new Function(s), null, {timeout: 20000}).catch(() => { throw Error('FAIL: timed out waiting for ' + what); }); },
    shot: p => page.screenshot({path: p, fullPage: false}),
    close: () => browser.close(),
  };
}
async function firefoxFace() {
  const ff = await firefoxLaunch();
  return {
    async at(w) {
      // the window is set by its outer size: the page's width is what is asked for
      await ff.call('POST', '/window/rect', {width: w, height: 900});
      const inner = await ff.js('return innerWidth;');
      if (inner !== w) await ff.call('POST', '/window/rect', {width: w + (w - inner), height: 900});
    },
    go: u => ff.go(u),
    js: s => ff.js(s),
    until: (s, what) => ff.waitFor(s, what, 20000).catch(() => { throw Error('FAIL: timed out waiting for ' + what); }),
    shot: p => ff.shot(p),
    close: () => ff.quit(),
  };
}
const asked = (Deno.env.get('ENGINES') || '').split(',').filter(Boolean);
const wk = (() => { try { return [...Deno.readDirSync(Deno.env.get('PLAYWRIGHT_BROWSERS_PATH') || '/nonexistent')].some(e => /^webkit-/.test(e.name)); } catch (_) { return false; } })();
const engines = asked.length ? asked : ['chromium', 'firefox'].concat(wk ? ['webkit'] : []);
if (!engines.includes('webkit')) console.log('webkit: not run here (no Playwright WebKit under PLAYWRIGHT_BROWSERS_PATH)');
try {
  for (const engine of engines) {
    console.log(`\n== ${engine}`);
    const face = engine === 'firefox' ? await firefoxFace()
      : engine === 'webkit' ? await playwrightFace(webkit, {headless: true})
      : await playwrightFace(chromium, {executablePath: Deno.env.get('CHROME_BIN'), headless: true});
    try { for (const w of WIDTHS) { await face.at(w); await check(engine, face, w); } }
    finally { await face.close(); }
  }
} finally {
  try { hub.kill('SIGTERM'); await hub.status; } catch (_) {}
}
console.log('\n== nothing went wrong');
try {
  assert(!/Traceback/.test(log.join('')), 'the server printed no traceback');
  assert((await run(['-c', OWN])).out === configBefore, 'the checkout\'s config/ is as it was');
} catch (e) { failures.push(String(e.message || e)); }
await Deno.remove(TMP, {recursive: true}).catch(() => {});
console.log(`\nwords_list_columns: ${passed} passed, ${failures.length} failed (${engines.join(', ')})`);
Deno.exit(failures.length ? 1 : 0);
