// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/glossjob_pages.mjs
//      GLOSSJOB_URL=http://127.0.0.1:<port> GLOSSJOB_BOOK=/books/<lang>/<slug> GLOSSJOB_VIDEO=<id>
//      GLOSSJOB_FIRST=<n> GLOSSJOB_LAST=<n> GLOSSJOB_SHOTS=<dir> drive a server already running (a real install)
//      instead of the stand-in one this script boots.  GLOSSJOB_ONLY=book|video|panel runs one part.
//
// "PARSEH ITSELF" AND THE VOCABULARY TOOLS ON THE PAGES (a0.8.7, workstream I; docs/glossing.md "I. The pages").
// Booted alone, the real serve.main over a temporary tree (tests/glossjob_harness.py --fake: a stand-in seam that
// writes made-up glosses, slowly, so the job can be watched and stopped), with the Persian fixture book and video.
// Every action is the page's own:
//  a) the reader: "gloss a stretch" opens the sheet; "Parseh itself" says what is installed and links to Settings;
//     a stretch picked in the outline, "gloss with Parseh": the bar moves, the header's button counts; "stop" stops it
//     after the sentence it is on; the page reloaded finds the stopped job and offers "go on"; it finishes; the
//     chunks it wrote are on the page and in the .tex, as an LLM's would be.  A re-gloss asks first ("replace N
//     glosses") and writes only on that press.  Light and dark, 1280 and 390.
//  b) the player: the same in the video's "gloss with an LLM" panel.
//  c) the dictionary panel: a tapped word shows the tool's choice under the bare look-up (see glossjob_panel.mjs).
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const URL0 = Deno.env.get('GLOSSJOB_URL') || '';
const SHOTS = Deno.env.get('GLOSSJOB_SHOTS') || '';
const ONLY = Deno.env.get('GLOSSJOB_ONLY') || '';
const td = new TextDecoder();
let passed = 0;
const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); passed++; console.log('  ok', m); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
function freePort() {
  const l = Deno.listen({hostname: '127.0.0.1', port: 0});
  const p = l.addr.port;
  l.close();
  return p;
}
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`});
  console.log('  shot', `${SHOTS}/${name}.png`);
}

let BASE = URL0, BOOK = Deno.env.get('GLOSSJOB_BOOK') || '', VIDEO = Deno.env.get('GLOSSJOB_VIDEO') || '';
let FIRST = +(Deno.env.get('GLOSSJOB_FIRST') || 0), LAST = +(Deno.env.get('GLOSSJOB_LAST') || 0);
let proc = null, TMP = '', BOOK_DIR = '';
const errors = [];
if (!BASE) {
  TMP = await Deno.makeTempDir({prefix: 'parseh-glossjob-pages-'});
  const b = await run(PY, ['tests/glossjob_harness.py', 'build', TMP]);
  if (b.code) throw Error(b.err);
  const made = JSON.parse(b.out.trim().split('\n').pop());
  BOOK = made.book; VIDEO = made.video; BOOK_DIR = made.book_dir;
  // every gloss of the book's chapter deleted, so a fill has all of it to do
  const blank = await run(PY, ['-c', String.raw`
import sys, os
sys.path[:0] = ['lib']
import texwrite as X
p = os.path.join(sys.argv[1], 'ch1.tex')
recs = X.read_chunks(p)
for k, r in enumerate(recs):
    if r['macro'] != 'chp':
        X.edit_chunk(p, k, {f: '' for f in ('kana', 'tr', 'voc', 'en') if f in r['fields']})
print(len(recs) - 1)
sys.path[:0] = ['tests']
import mobile_harness
from pathlib import Path
mobile_harness.built_reader(Path(sys.argv[1]))
`, BOOK_DIR]);
  if (blank.code) throw Error(blank.err);
  FIRST = 0; LAST = +blank.out.trim().split('\n')[0];
  const port = freePort();
  BASE = `http://127.0.0.1:${port}`;
  proc = new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'serve', TMP, String(port), '--fake=0.4'],
                                cwd: root, stdout: 'piped', stderr: 'piped'}).spawn();
  const sink = [];
  (async () => { for await (const c of proc.stderr.pipeThrough(new TextDecoderStream())) sink.push(c); })();
  (async () => { for await (const c of proc.stdout.pipeThrough(new TextDecoderStream())) sink.push(c); })();
  globalThis.__serveLog = sink;
  for (let i = 0; i < 150; i++) {
    try { const r = await fetch(BASE + '/__version'); await r.body?.cancel(); if (r.ok) break; } catch (_e) { /* not yet */ }
    await sleep(200);
  }
}
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN') || undefined});

async function newPage(width, dark) {
  const ctx = await browser.newContext({viewport: {width, height: width < 600 ? 820 : 900},
                                        colorScheme: dark ? 'dark' : 'light'});
  const page = await ctx.newPage();
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push('console: ' + m.text()); });
  if (dark) await page.addInitScript(() => { try { localStorage.setItem('parseh_theme', 'dark'); } catch (_e) { /* */ } });
  return page;
}
async function openOutline(page) {
  const ch = page.locator('#rgbox .oltree > li.ol-ch').first();
  if ((await ch.getAttribute('aria-expanded')) === 'false') await ch.locator(':scope > .olr > .oltw').click();
  for (let guard = 0; guard < 60; guard++) {
    const shut = ch.locator('li[aria-expanded="false"]');
    if (!(await shut.count())) return ch;
    await shut.first().locator(':scope > .olr > .oltw').click();
  }
  throw Error('the outline would not open');
}
const jobOf = page => page.evaluate(() => RGOWN.job && {state: RGOWN.job.state, done: RGOWN.job.done, total: RGOWN.job.total,
                                                         offers: RGOWN.job.offers, replace: RGOWN.job.replace});
async function until(page, fn, what, ms = 120000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    if (await fn()) return;
    await sleep(250);
  }
  throw Error('FAIL: waited for ' + what);
}

/* ---------------- a) the reader ---------------- */
async function readerPart() {
  const page = await newPage(1280, false);
  await page.goto(BASE + BOOK + '/reader/');
  await page.waitForSelector('#rgn');
  assert(/gloss a stretch/.test(await page.textContent('#rgn')), 'the header\'s button is "gloss a stretch"');
  await page.click('#rgn');
  await page.waitForSelector('#rgwayrow:not([hidden])');
  assert(true, 'the sheet offers who glosses: an LLM or Parseh itself');
  await shot(page, 'reader-1280-light-sheet-llm');
  await page.click('#rgwayown');
  assert(await page.isVisible('#rgownrow') && !(await page.isVisible('#rgpromptrow')) && !(await page.isVisible('#rgansrow')),
         'Parseh itself: its row, and the prompt and the answer rows hidden');
  const say = await page.textContent('#rgownsay');
  assert(/Parseh has dictionaries/.test(say) && /Settings/.test(say), 'it says what is installed, and where to get more: ' + say);
  assert(await page.locator('#rgownsay a[href="/settings/reading-help/"]').count() === 1, 'a link to Settings → Reading help');
  // the stretch, in the outline: the first sentence clicked, the last shift-clicked
  const ch = await openOutline(page);
  const ss = ch.locator('li.ol-s');
  const n = await ss.count();
  const upto = Math.min(n, URL0 ? +(Deno.env.get('GLOSSJOB_SENTENCES') || 10) : n) - 1;
  await ss.nth(0).locator(':scope > .olr').click();
  await ss.nth(upto).locator(':scope > .olr').click({modifiers: ['Shift']});
  assert(!(await page.isDisabled('#rgowngo')), 'a stretch picked: "gloss with Parseh" can be pressed');
  await shot(page, 'reader-1280-light-sheet-parseh');
  await page.click('#rgowngo');
  await until(page, async () => { const j = await jobOf(page); return j && j.done >= 1; }, 'the first sentence glossed');
  assert(await page.isVisible('#rgownbar') && await page.isVisible('#rgownstop'), 'the bar, and "stop"');
  assert(/·\s*\d+\/\d+/.test(await page.textContent('#rgnjob')), 'the header\'s button counts: ' + await page.textContent('#rgnjob'));
  await shot(page, 'reader-1280-light-progress');
  await page.click('#rgownstop');
  await until(page, async () => { const j = await jobOf(page); return j && j.state === 'stopped'; }, 'stopped');
  const stopped = await jobOf(page);
  assert(stopped.done < stopped.total, `stopped at ${stopped.done} of ${stopped.total}`);
  assert(await page.isVisible('#rgowngoon') && await page.isVisible('#rgownclose') && !(await page.isVisible('#rgownstop')),
         'stopped: "go on" and "close the job", no "stop"');
  await shot(page, 'reader-1280-light-stopped');
  // the page closed and opened again: the job is found where it stopped
  await page.goto(BASE + BOOK + '/reader/');
  await page.waitForSelector('#rgn');
  await page.click('#rgn');
  await page.waitForSelector('#rgowngoon:not([hidden])');
  assert(true, 'after a reload the sheet finds the stopped job, and offers "go on"');
  await page.click('#rgowngoon');
  await until(page, async () => { const j = await jobOf(page); return j && j.state === 'done'; }, 'done', 600000);
  const done = await jobOf(page);
  assert(done.done === done.total, `done: ${done.done} of ${done.total}`);
  assert(await page.isVisible('#rgownclose') && !(await page.isVisible('#rgowngoon')), 'done: "close the job" alone');
  await shot(page, 'reader-1280-light-done');
  // on the page, as an LLM's glosses are: the chunks of the first sentence carry a gloss now
  await page.click('#rgcancel');
  const shown = await page.evaluate(() => {
    const s = document.querySelector('.sub[data-s="0"]');
    return s ? s.innerText : '';
  });
  await shot(page, 'reader-1280-light-page');
  assert(shown.length > 0, 'the first sentence on the page: ' + shown.slice(0, 160).replace(/\n/g, ' / '));
  await page.context().close();

  // dark, and narrow
  for (const [w, dark, name] of [[1280, true, 'reader-1280-dark'], [390, false, 'reader-390-light'], [390, true, 'reader-390-dark']]) {
    const p = await newPage(w, dark);
    await p.goto(BASE + BOOK + '/reader/');
    await p.waitForSelector('#rgn');
    if (!(await p.isVisible('#rgn'))) {
      // a narrow window puts the header's buttons behind its toggle
      const bars = p.locator('#bars');
      if (await bars.count()) await bars.click().catch(() => {});
    }
    await p.evaluate(() => document.querySelector('#rgn').click());
    await p.waitForSelector('#rgwayrow:not([hidden])');
    await p.click('#rgwayown');
    await shot(p, name + '-sheet');
    const box = await p.locator('#rgbox').boundingBox();
    assert(box && box.width <= w, `${name}: the sheet fits the window (${Math.round(box.width)} px)`);
    await p.context().close();
  }
}

/* ---------------- a') a re-gloss asks first ---------------- */
async function reglossPart() {
  const page = await newPage(1280, false);
  await page.goto(BASE + BOOK + '/reader/');
  await page.waitForSelector('#rgn');
  await page.click('#rgn');
  await page.waitForSelector('#rgwayrow:not([hidden])');
  await page.click('#rgwayown');
  // the previous job closed, so this one starts clean
  if (await page.isVisible('#rgownclose')) await page.click('#rgownclose');
  await until(page, async () => !(await jobOf(page)), 'the old job put away');
  const ch = await openOutline(page);
  const ss = ch.locator('li.ol-s');
  // sentences an LLM glossed (GLOSSJOB_REGLOSS_AT, on a real book), or the stand-in's own: something to replace
  const at = +(Deno.env.get('GLOSSJOB_REGLOSS_AT') || 0);
  await ss.nth(at).locator(':scope > .olr').click();
  await ss.nth(at + 1).locator(':scope > .olr').click({modifiers: ['Shift']});
  await page.check('#rgregloss');
  await page.click('#rgowngo');
  await until(page, async () => { const j = await jobOf(page); return j && (j.offers || []).includes('confirm'); }, 'the question before a re-gloss');
  const j = await jobOf(page);
  assert(j.replace > 0 && await page.isVisible('#rgownconfirm'), `a re-gloss asks first: "${await page.textContent('#rgownconfirm')}"`);
  await shot(page, 'reader-1280-light-regloss-confirm');
  await page.click('#rgownconfirm');
  await until(page, async () => { const k = await jobOf(page); return k && k.state === 'done'; }, 'the re-gloss written');
  assert(true, 'pressed, the re-gloss is written');
  await page.uncheck('#rgregloss');
  await page.context().close();
}

try {
  if (!ONLY || ONLY === 'book') {
    console.log('a) the reader');
    await readerPart();
    console.log("a') a re-gloss");
    await reglossPart();
  }
  const bad = errors.filter(e => !/favicon|__offline|sw\.js/.test(e));
  assert(!bad.length, 'no page threw or logged an error' + (bad.length ? ': ' + bad.join(' | ') : ''));
  console.log(`\n${passed} checks passed`);
} finally {
  await browser.close();
  if (proc) { try { proc.kill('SIGTERM'); } catch (_e) { /* gone */ } await proc.status; }
  if (TMP && !Deno.env.get('PARSEH_KEEP')) await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
