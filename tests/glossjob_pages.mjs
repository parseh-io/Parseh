// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { assert, check, done, helper, skipped, still, until } from './lib/check.mjs';
import { frames } from './lib/kitrest.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/glossjob_pages.mjs
//      GLOSSJOB_URL=http://127.0.0.1:<port> GLOSSJOB_BOOK=/books/<lang>/<slug> GLOSSJOB_VIDEO=<id>
//      GLOSSJOB_FIRST=<n> GLOSSJOB_LAST=<n> GLOSSJOB_SHOTS=<dir> drive a server already running (a real install)
//      instead of the stand-in one this script boots.  GLOSSJOB_ONLY=book|video|add|addbook|panel|app|device|late (vocab: the list, after a run of book) runs one part.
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
// what Parseh chose, drawn: a glossing on a real server, seconds alone, past 60 s with three suites beside it (12-26)
const CHOSEN_MS = 180000;
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const URL0 = Deno.env.get('GLOSSJOB_URL') || '';
const SHOTS = Deno.env.get('GLOSSJOB_SHOTS') || '';
const ONLY = Deno.env.get('GLOSSJOB_ONLY') || '';
const td = new TextDecoder();
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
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
async function build(tree) {
  TMP = tree;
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
  const vblank = await run(PY, ['-c', String.raw`
import sys
sys.path[:0] = ['lib', 'youtube/lib']
import annwrite
d = sys.argv[1]
segs = annwrite.read(d)['segments']
done = 0
for i, sg in enumerate(segs):
    if done >= 4:
        break
    if sg.get('chunks'):
        for j, _c in enumerate(sg['chunks']):
            annwrite.edit_chunk(d, i, j, {f: '' for f in ('kana', 'tr', 'voc', 'en')})
        done += 1
`, made.video_dir]);
  if (vblank.code) throw Error(vblank.err);
}
if (!BASE) {
  // the dictionaries of this checkout (dict/*.db), where it has them, so the readers' dictionary panels open: what
  // Parseh chose (e) is drawn there; the chooser itself stays the stand-in.  GLOSSJOB_DATA names another folder.
  const DATA = Deno.env.get('GLOSSJOB_DATA') || root;
  let withDict = false;
  try { withDict = [...Deno.readDirSync(DATA + '/dict')].some(f => f.name.endsWith('.db')); } catch (_e) { /* none */ }
  proc = await startServer({harness: 'tests/glossjob_harness.py', build, ready: '/__version',
                            args: ['serve', '{tree}', '{port}', '--fake=0.4', ...(withDict ? ['--data', DATA, '--dict-only'] : [])]});
  BASE = proc.base;
}
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN') || undefined});

async function newPage(width, dark) {
  const ctx = await browser.newContext({viewport: {width, height: width < 600 ? 820 : 900},
                                        colorScheme: dark ? 'dark' : 'light'});
  const page = await ctx.newPage();
  // "you were at 1.2 on another device": a place the tree's earlier runs left, which a person answers first
  await page.addLocatorHandler(page.locator('.pf-bar .pf-stay'), async l => { await l.click(); });
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push('console: ' + m.text()); });
  // each page its own theme: a dark page writes the tree's preference, which the next page would otherwise inherit
  await page.addInitScript(t => { try { localStorage.setItem('parseh_theme', t); } catch (_e) { /* */ } }, dark ? 'dark' : 'light');
  // and said to the tree's preferences once loaded, so the server's copy (a dark page's, earlier) does not win
  page.on('load', () => page.evaluate(t => {
    try {
      localStorage.setItem('parseh_theme', t);
      if (window.ParsehPrefs) ParsehPrefs.themeChanged(t);
      if (window.Parseh && Parseh.theme) Parseh.theme.apply();
    } catch (_e) { /* a page without them */ }
  }, dark ? 'dark' : 'light').catch(() => {}));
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
// WHERE NOTHING MAY APPEAR: the answer that could bring it is in, and what is read then stands still.  Not the whole
// page's requests: on a busy disk the saves of the settings hold others of them for half a minute
async function settled(answer, read, what) {
  const r = await answer;
  assert(r, what + ': asked and answered');
  await r.finished();
  return still(read, what, {quiet: 300});
}
const jobId = page => page.evaluate(() => RGOWN.job ? RGOWN.job.id : null);
const jobOf = page => page.evaluate(() => RGOWN.job && {state: RGOWN.job.state, done: RGOWN.job.done, total: RGOWN.job.total,
                                                         offers: RGOWN.job.offers, replace: RGOWN.job.replace});
// the shared until, its failure saying the page's job
const jobUntil = (page, fn, what, ms = 120000) => until(fn, what, {ms, every: 250, show: async () => !(page && page.evaluate) ? '' :
  'the job: ' + JSON.stringify(await page.evaluate(() => typeof RGOWN === 'object' && RGOWN.job || (typeof OWN === 'object' && OWN.job) || null)
    .catch(() => null)).slice(0, 1200)});

// THE WORDS OF THE OTHER WAY: with Parseh chosen nothing is sent, so no line it shows may speak of sending, a prompt
// or an answer; with the LLM chosen, the same lines are back
const LLM_WORDS = /\bsent\b|\bprompt\b|\bthe answer\b/i;
async function wordsOf(page, scope) {
  return await page.evaluate(sc => [...document.querySelectorAll(sc + ' .anote, ' + sc + ' .nstate, ' + sc + ' .olfold')]
    .filter(el => el.offsetParent !== null).map(el => (el.textContent || '') + ' ' + (el.title || '')).join(' | '), scope);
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
  {
    const w = await wordsOf(page, '#rgbox');
    assert(!LLM_WORDS.test(w) && /glossed whole|Whole sentences are glossed/.test(w) && /after you confirm/.test(w),
           'its notes in its own words: nothing sent, no prompt, no answer: ' + w.match(LLM_WORDS));
  }
  assert(await page.locator('#rgownsay a[href="/settings/reading-help/"]').count() === 1, 'a link to Settings → Reading help');
  assert(await page.locator('#rgownsay a[href="/settings/sentence-model/"]').count() === 1, 'and one to Settings → Models');
  assert(!/quality|better|best|accura/i.test(say), 'no promise of quality in the option\'s sentence');
  // the stretch, in the outline: the first sentence clicked, the last shift-clicked
  const ch = await openOutline(page);
  const ss = ch.locator('li.ol-s');
  const n = await ss.count();
  const upto = Math.min(n, URL0 ? +(Deno.env.get('GLOSSJOB_SENTENCES') || 10) : n) - 1;
  await ss.nth(0).locator(':scope > .olr').click();
  await ss.nth(upto).locator(':scope > .olr').click({modifiers: ['Shift']});
  assert(!(await page.isDisabled('#rgowngo')), 'a stretch picked: "gloss with Parseh" can be pressed');
  await jobUntil(page, async () => /on this computer, with what is installed/.test(await page.textContent('#rgownest')),
              'how long it would take, before it starts', 120000);
  {
    const est = await page.textContent('#rgownest');
    assert(/^(About|Less than) .* for \d+ sentences? on this computer/.test(est) && !/quality|better|best|accura/i.test(est),
           'before it starts, how long it would take here: ' + est);
  }
  await shot(page, 'reader-1280-light-sheet-parseh');
  await page.click('#rgowngo');
  await jobUntil(page, async () => { const j = await jobOf(page); return j && j.done >= 1; }, 'the first sentence glossed');
  // the sheet at ONE look, the job running and its time left on the line: read thing by thing, a slow machine's job is
  // over before the last of them
  const run = await jobUntil(page, () => page.evaluate(() => {
    const q = x => document.querySelector(x), line = q('#rgownline').textContent.split('\n')[0];
    return RGOWN.job && RGOWN.job.state === 'running' && / left$/.test(line) &&
      {line, est: q('#rgownest').textContent, bar: !!q('#rgownbar').offsetParent, stop: !!q('#rgownstop').offsetParent, count: q('#rgnjob').textContent};
  }), 'the time left on the line, the job running');
  assert(/^Glossing on this computer — \d+ of \d+ sentences? · .* left$/.test(run.line), 'the bar says the time left: ' + run.line);
  assert(!run.est, 'a job under way: no estimate beside its bar');
  assert(run.bar && run.stop, 'the bar, and "stop"');
  assert(/·\s*\d+\/\d+/.test(run.count), 'the header\'s button counts: ' + run.count);
  await shot(page, 'reader-1280-light-progress');
  await page.click('#rgownstop');
  await jobUntil(page, async () => { const j = await jobOf(page); return j && j.state === 'stopped'; }, 'stopped');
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
  await jobUntil(page, async () => { const j = await jobOf(page); return j && j.state === 'done'; }, 'done', 600000);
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
  await jobUntil(page, async () => !(await jobOf(page)), 'the old job put away');
  const ch = await openOutline(page);
  const ss = ch.locator('li.ol-s');
  // sentences an LLM glossed (GLOSSJOB_REGLOSS_AT, on a real book), or the stand-in's own: something to replace
  const at = +(Deno.env.get('GLOSSJOB_REGLOSS_AT') || 0);
  await ss.nth(at).locator(':scope > .olr').click();
  await ss.nth(at + 1).locator(':scope > .olr').click({modifiers: ['Shift']});
  await page.check('#rgregloss');
  await page.click('#rgowngo');
  await jobUntil(page, async () => { const j = await jobOf(page); return j && (j.offers || []).includes('confirm'); }, 'the question before a re-gloss');
  const j = await jobOf(page);
  assert(j.replace > 0 && await page.isVisible('#rgownconfirm'), `a re-gloss asks first: "${await page.textContent('#rgownconfirm')}"`);
  await shot(page, 'reader-1280-light-regloss-confirm');
  await page.click('#rgownconfirm');
  await jobUntil(page, async () => { const k = await jobOf(page); return k && k.state === 'done'; }, 'the re-gloss written');
  assert((await jobOf(page)).state === 'done', 'pressed, the re-gloss is written');
  await page.uncheck('#rgregloss');
  await page.context().close();
}

/* ---------------- b) the player ---------------- */
const FAKE_YT = `window.YT = {Player: function (el, o) {
  var t = 0, going = false, self = this;
  this.getCurrentTime = function () { return t; }; this.getDuration = function () { return 600; };
  this.seekTo = function (s) { t = +s || 0; }; this.playVideo = function () { going = true; };
  this.pauseVideo = function () { going = false; }; this.getPlayerState = function () { return going ? 1 : 2; };
  this.getPlaybackRate = function () { return 1; }; this.setPlaybackRate = function () {};
  this.mute = function () {}; this.unMute = function () {}; this.isMuted = function () { return false; };
  setTimeout(function () { if (o.events && o.events.onReady) o.events.onReady({target: self}); }, 20);
}};
if (window.onYouTubeIframeAPIReady) window.onYouTubeIframeAPIReady();`;
async function playerPage(width, dark) {
  const page = await newPage(width, dark);
  await page.context().route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, route => {
    if (route.request().url() === 'https://www.youtube.com/iframe_api')
      return route.fulfill({contentType: 'text/javascript', body: FAKE_YT});
    return route.abort();
  });
  await page.goto(BASE + '/youtube/v/' + VIDEO + '/');
  await page.waitForSelector('#segs .seg');
  return page;
}
async function pickCaption(page, i) {
  const el = page.locator(`#segs .seg[data-i="${i}"]`);
  await el.scrollIntoViewIfNeeded();
  // as a hand does at a phone's width: the caption scrolled to just above the panel, where nothing covers it,
  // and looked at again once the page has settled (the pinned player lays itself out on a scroll)
  const look = () => page.evaluate(n => {
    const el = document.querySelector(`#segs .seg[data-i="${n}"]`);
    const panel = document.querySelector('#rgpanel:not([hidden])');
    const floor = panel ? panel.getBoundingClientRect().top : innerHeight;
    const r = el.getBoundingClientRect(), x = r.left + 8, y = r.top + 8;
    const at = document.elementFromPoint(x, y);
    return {x, y, ok: !!at && el.contains(at), floor, h: el.offsetHeight, top: r.top,
            at: at ? at.outerHTML.slice(0, 160) : null};
  }, i);
  const rest = () => still(look, `caption ${i} to stand still`, {quiet: 200});
  let free = await rest();
  for (let k = 0; k < 3 && !free.ok; k++) {
    await page.evaluate(d => scrollBy(0, d), free.top - (free.floor - Math.min(80, free.h + 16)));
    free = await rest();
  }
  if (!free.ok) throw Error(`caption ${i} cannot be reached above the panel (at ${free.y}, the panel at ${free.floor}): ${free.at}`);
  await page.mouse.click(free.x, free.y);
}
async function playerPart() {
  // GLOSSJOB_PW / GLOSSJOB_PDARK: the job driven at another width and theme (390 and dark: a phone's)
  const PW = +(Deno.env.get('GLOSSJOB_PW') || 1280), PDARK = Deno.env.get('GLOSSJOB_PDARK') === '1';
  const PN = `player-${PW}-${PDARK ? 'dark' : 'light'}`;
  const page = await playerPage(PW, PDARK);
  const vfrom = +(Deno.env.get('GLOSSJOB_VFROM') || 0), vto = +(Deno.env.get('GLOSSJOB_VTO') || 3);
  assert(/gloss a stretch/.test(await page.textContent('#rgn')), 'the player\'s button is "gloss a stretch"');
  await page.click('#rgn');
  await page.waitForSelector('#rgwayrow:not([hidden])');
  await shot(page, PN + '-panel-llm');
  await page.click('#rgwayown');
  assert(await page.isVisible('#rgownpart') && !(await page.isVisible('#rgllmpart')), 'Parseh itself: its part, the LLM\'s hidden');
  {
    const w = await wordsOf(page, '#rgpanel');
    assert(!LLM_WORDS.test(w) && /after you confirm/.test(w), 'its notes in its own words: ' + w.match(LLM_WORDS));
    await page.click('#rgwayllm');
    assert(/not sent, and the answer replaces them/.test(await wordsOf(page, '#rgpanel')), 'and the LLM\'s words back with the LLM');
    await page.click('#rgwayown');
  }
  const say = await page.textContent('#rgownsay');
  assert(/Parseh has dictionaries/.test(say), 'it says what is installed: ' + say);
  await pickCaption(page, vfrom);
  await pickCaption(page, vto);
  if (await page.isDisabled('#rgowngo')) {
    await shot(page, PN + '-picked');
    console.log('    the slots:', await page.textContent('#rgfrom'), '/', await page.textContent('#rgto'), '| title:', await page.getAttribute('#rgowngo', 'title'));
  }
  assert(!(await page.isDisabled('#rgowngo')), `captions ${vfrom} to ${vto} picked: "gloss with Parseh" can be pressed`);
  await jobUntil(page, async () => /on this computer, with what is installed|^Nothing/.test(await page.textContent('#rgownest')),
              'how long it would take, before it starts (the line: ' + await page.textContent('#rgownest') + ')', 30000);
  assert(/ for \d+ captions? on this computer/.test(await page.textContent('#rgownest')),
         'before it starts, how long it would take here: ' + await page.textContent('#rgownest'));
  assert(await page.locator('#rgownsay a[href="/settings/sentence-model/"]').count() === 1, 'a link to Settings → Models');
  const stretch = () => page.evaluate(([a, b]) => [...document.querySelectorAll('#segs .seg')]
    .filter(el => +el.dataset.i >= a && +el.dataset.i <= b).map(el => el.innerText).join(' / '), [vfrom, vto]);
  const before = await stretch();
  // the job of this press, not one an earlier run left done on the panel
  const vstate = async () => (await (await fetch(BASE + '/youtube/api/glossjob/state', {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify({video: VIDEO})})).json()).job || {};
  const oldJob = (await vstate()).id || null;
  await page.click('#rgowngo');
  await jobUntil(page, async () => (await vstate()).id !== oldJob, 'a new job started');
  await jobUntil(page, async () => /Starting|Glossing|Done|Stopped/.test(await page.textContent('#rgownline')), 'the job under way');
  await shot(page, PN + '-progress');
  if (await page.isVisible('#rgownstop')) {
    await page.click('#rgownstop');
    await jobUntil(page, async () => await page.isVisible('#rgowngoon') || /^Done/.test(await page.textContent('#rgownline')), 'stopped');
    if (await page.isVisible('#rgowngoon')) {
      await shot(page, PN + '-stopped');
      assert(await page.isEnabled('#rgowngoon') && !(await page.isVisible('#rgownstop')), 'the video\'s job stopped, "go on" offered');
      // the page opened again finds it
      await page.goto(BASE + '/youtube/v/' + VIDEO + '/');
      await page.waitForSelector('#segs .seg');
      await page.click('#rgn');
      await page.waitForSelector('#rgowngoon:not([hidden])');
      assert(true, 'after a reload the panel finds the stopped job');
      await page.click('#rgowngoon');
    }
  }
  await jobUntil(page, async () => (await vstate()).state === 'done' && /^Done/.test(await page.textContent('#rgownline')),
              'the video\'s job done', 600000);
  // the phrase's cloud says the gloss the job wrote, as it says an LLM's: hovered, on the page as it stands
  const st = await (await fetch(BASE + '/youtube/api/glossjob/state', {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify({video: VIDEO})})).json();
  let k = -1, jj = -1;
  for (const key of Object.keys(st.job.segments).map(Number).sort((a, b) => a - b)) {
    jj = (st.job.segments[key].chunks || []).findIndex(c => c.en);
    if (jj >= 0) { k = key; break; }
  }
  const want = k >= 0 ? st.job.segments[k].chunks[jj].en : '';
  assert(want, `caption ${k}'s phrase ${jj} has a gloss written by the job: "${want}"`);
  await page.click('#rgclose');
  const w = page.locator(`#segs .seg[data-i="${k}"] .w[data-j="${jj}"]`);
  await w.scrollIntoViewIfNeeded();
  if (PW < 600) await w.click(); else await w.hover();
  await page.waitForSelector('#cloud:not([hidden])');
  const cloud = await page.textContent('#cloud');
  assert(cloud.includes(want), `hovered, its cloud says it, as an LLM's gloss is said: ${cloud.slice(0, 200)}`);
  void before; void stretch;
  await shot(page, PN + '-done');
  await page.context().close();
  for (const [w, dark, name] of [[1280, true, 'player-1280-dark'], [390, false, 'player-390-light']]) {
    const p = await playerPage(w, dark);
    await frames(p);
    const vis = await p.isVisible('#rgn');
    if (vis) {
      await p.click('#rgn');
      await p.waitForSelector('#rgwayrow:not([hidden])');
      await p.click('#rgwayown');
    }
    await shot(p, name + (vis ? '-panel' : ''));
    assert(vis ? await p.isVisible('#rgwayrow') : !(await p.isVisible('#rgwayrow')),
           `${name}: ${vis ? 'the panel with Parseh itself' : 'no "gloss a stretch" here (the phone\'s form writes nothing)'}`);
    await p.context().close();
  }
}

/* ---------------- c) adding a video with "Parseh itself" ---------------- */
async function addVideoPart() {
  const page = await newPage(1280, false);
  await page.context().route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, route => {
    if (route.request().url() === 'https://www.youtube.com/iframe_api')
      return route.fulfill({contentType: 'text/javascript', body: FAKE_YT});
    return route.abort();
  });
  await page.goto(BASE + '/youtube/add/?src=yt');
  await page.waitForSelector('#q2 .path[data-by="own"]');
  assert(/Parseh itself/.test(await page.textContent('#q2 .path[data-by="own"]')), '"Who writes the glosses?" has a third answer: Parseh itself');
  await page.click('#q2 .path[data-by="own"]');
  await page.waitForSelector('#step-empty-3:not([hidden])');
  await page.selectOption('#lang', 'fa');
  await jobUntil(page, async () => /Parseh has/.test(await page.textContent('#ownsay')), 'the step says what is installed');
  const say = await page.textContent('#ownsay');
  assert(/^For .* Parseh has/.test(say) && /Settings/.test(say), 'it says what is installed for the language, and where more is: ' + say);
  assert(/Parseh gloss/.test(await page.textContent('#empty')), 'its button: ' + await page.textContent('#empty'));
  await page.click('#step-empty-3 .hbtn');
  {
    const w = await page.evaluate(() => [...document.querySelectorAll('#how-empty p, footer.idx')]
      .filter(el => el.offsetParent !== null && getComputedStyle(el).display !== 'none')
      .map(el => [...el.childNodes].filter(n => n.nodeType === 3 || !n.hidden).map(n => n.textContent).join('')).join(' | '));
    assert(!/left blank for you|youtube\/PROMPT\.md|that prompt asks/.test(w) && /Parseh writes every/.test(w),
           'its "how this works" says Parseh writes the glosses, and the foot no longer speaks of the prompt');
  }
  await page.click('#step-empty-3 .hbtn');
  const id = 'Ab' + String(Date.now()).slice(-9);
  await page.fill('#url', 'https://www.youtube.com/watch?v=' + id);
  // a title and a channel typed, so the server does not ask YouTube for them
  await page.evaluate(() => { for (const [i, v] of [['ov_title', 'A test of Parseh itself'], ['ov_channel', 'Nobody']]) {
    const el = document.getElementById(i); el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); } });
  await page.fill('#transcript', '0:01\nسلام دنیا\n0:05\nخداحافظ دوست من\n0:09\nمن کتاب را خواندم\n');
  await page.locator('#q2').scrollIntoViewIfNeeded();
  await page.evaluate(() => document.getElementById('q2lab').scrollIntoView());
  await shot(page, 'add-video-1280-light-who');
  await page.evaluate(() => document.getElementById('step-empty-3').scrollIntoView());
  await shot(page, 'add-video-1280-light-own-step');
  await page.click('#empty');
  await page.waitForURL(/\/youtube\/v\/[^/]+\/$/, {timeout: 60000});
  assert(true, 'added, the player opened: ' + page.url());
  await page.waitForSelector('#segs .seg');
  await page.waitForSelector('#rgownpart:not([hidden])', {timeout: 20000});
  assert(await page.isVisible('#rgownline'), 'the player opened its panel on Parseh\'s job');
  await jobUntil(page, async () => /^Done/.test(await page.textContent('#rgownline')), 'the new video glossed by Parseh', 300000);
  const line = await page.textContent('#rgownline');
  assert(/3 of 3|3 captions/.test(line) || /^Done/.test(line), 'the whole video: ' + line);
  await shot(page, 'add-video-1280-light-player-done');
  await page.context().close();
}

/* ---------------- d) adding a book, and text to it, with "Parseh itself" ---------------- */
async function addBookPart() {
  const page = await newPage(1280, false);
  await page.goto(BASE + '/books/add/?path=new');
  await page.waitForSelector('#lane-new:not([hidden])');
  await page.selectOption('#lang', 'fa');
  await jobUntil(page, async () => /Parseh has/.test(await page.textContent('#mkownsay')), 'way 1 says what is installed');
  assert(await page.isVisible('#mkown'), 'beside "Make the draft": ' + await page.textContent('#mkown'));
  const title = 'کتاب آزمون ' + String(Date.now()).slice(-6);
  await page.fill('#title', title);
  await page.fill('#title_latin', 'Ketab-e azmun ' + String(Date.now()).slice(-6));
  await page.fill('#chtext', 'من کتاب را خواندم. او به خانه رفت.\n\nهوا سرد بود. ما چای نوشیدیم.');
  await page.evaluate(() => document.getElementById('step-new-3').scrollIntoView());
  await shot(page, 'add-book-1280-light-make');
  assert(!(await page.isDisabled('#mkown')), 'with a title and a chapter it can be pressed');
  await page.click('#mkown');
  await page.waitForURL(/\/reader\/(#parseh-gloss)?$/, {timeout: 120000})
    .catch(async e => { throw Error(e.message + ' -- the page said: ' + await page.textContent('#eresult')); });
  const reader = page.url().replace(/#.*$/, '');
  assert(await page.locator('#reader, .reader, main').count() > 0 && /\/reader\/$/.test(reader), 'drafted, the reader opened: ' + reader);
  await page.waitForSelector('#rgownrow:not([hidden])', {timeout: 30000}).catch(async e => {
    throw Error(e.message + ' -- ' + JSON.stringify(await page.evaluate(() => ({on: typeof RGOWN === 'object' && RGOWN.on,
      rgn: !!document.querySelector('#rgn'), shown: !!(document.querySelector('#rgn') || {}).offsetParent,
      hash: location.hash}))) + ' ' + errors.join(' | '));
  });
  assert(await page.isVisible('#rgbox'), 'the reader opened its sheet on Parseh\'s job');
  await jobUntil(page, async () => /^Done/.test(await page.textContent('#rgownline')), 'the new book glossed by Parseh', 300000);
  await shot(page, 'add-book-1280-light-reader-done');
  const book = reader.replace(BASE, '').replace(/\/reader\/$/, '');
  const st0 = await (await fetch(BASE + book + '/reader/__glossjob/state', {method: 'POST', body: '{}'})).json();
  assert(st0.job.first === 0 && st0.job.last === st0.whole[1], `the whole book: chunks ${st0.job.first} to ${st0.job.last}`);
  // way 2: more text onto it, and Parseh glosses just that
  await page.goto(BASE + '/books/add/?path=extend');
  await page.waitForSelector('#lane-extend:not([hidden])');
  await page.selectOption('#addinto', book);
  await jobUntil(page, async () => await page.isVisible('#addown') && /Parseh has/.test(await page.textContent('#addownsay')), 'way 2 says what is installed');
  await page.fill('#aptext', 'باران آمد. ما در خانه ماندیم.');
  await page.evaluate(() => document.getElementById('step-add-4').scrollIntoView());
  await shot(page, 'add-text-1280-light-add');
  await page.click('#addown');
  await page.waitForSelector('#ownstarted', {timeout: 60000});
  assert(true, 'added, and it says Parseh is glossing what was added: ' + await page.textContent('#ownstarted'));
  await shot(page, 'add-text-1280-light-started');
  let st;
  await jobUntil(page, async () => { st = await (await fetch(BASE + book + '/reader/__glossjob/state', {method: 'POST', body: '{}'})).json();
                                  return st.job && st.job.state === 'done'; }, 'the added text glossed');
  assert(st.job.first === st0.whole[1] + 1 && st.job.last === st.whole[1],
         `just the text added: chunks ${st.job.first} to ${st.job.last} (the book had 0 to ${st0.whole[1]})`);
  await page.context().close();
}

/* ---------------- e) the vocabulary tools: what Parseh chose in this sentence ---------------- */
const choiceOf = (page, sel) => page.evaluate(sel => {
  const b = document.querySelector(sel);
  if (!b) return null;
  return {head: (b.querySelector('.dhead, h4') || {}).textContent || '', n: b.querySelectorAll('.pch').length,
          first: (b.querySelector('.pch') || {}).innerText || '',
          buttons: [...b.querySelectorAll('.pch-voc button')].slice(0, 3).map(x => x.textContent),
          top: b.parentNode.firstElementChild === b};
}, sel);
async function panelPart() {
  // the reader's cloud
  const page = await newPage(1280, false);
  const asked = [];
  page.on('requestfinished', async r => {
    if (/__lookup$|__choose$|\/api\/lookup$|\/api\/choose$/.test(r.url())) {
      const t = r.timing();
      asked.push([r.url().split('/').pop(), Math.round(t.responseEnd - t.requestStart)]);
    }
  });
  await page.goto(BASE + BOOK + '/reader/');
  if (!(await page.waitForFunction(() => typeof DICT === 'object' && DICT.ready && DICT.words, null, {timeout: 30000})
          .then(() => true, () => false))) {
    skipped('the dictionary panel', 'no dictionary here to draw it with (GLOSSJOB_DATA names a folder with dict/)');
    await page.context().close();
    return;
  }
  await page.evaluate(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); });
  const c = +(Deno.env.get('GLOSSJOB_CHUNK') || await page.evaluate(async () => {
    // the dictionary panel is drawn for a chunk nobody has written a vocabulary line for: the first such that the
    // chooser has something for, asked of its door first
    let any = -1, tried = 0;
    for (const el of document.querySelectorAll('.p1 [data-c]')) {
      const n = +el.dataset.c, s = SRC[n] || [];
      if (!s[1] || s[4]) continue;
      if (any < 0) any = n;
      if (tried++ > 40) break;
      const j = await (await fetch('__choose', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({text: s[1], sentence: chunkCtx(n).sentence || ''})})).json();
      if (j.choices.length) return n;
    }
    return any;
  }));
  const w = page.locator(`.p1 [data-c="${c}"]`);
  await w.scrollIntoViewIfNeeded();
  await w.hover();
  await page.waitForSelector('#cloud:not([hidden]) .dict > *', {timeout: 30000});
  const bareFirst = await page.evaluate(() => !document.querySelector('#cloud .pchoice'));
  await page.waitForSelector('#cloud .pchoice', {timeout: 60000});
  const r = await choiceOf(page, '#cloud .dict > .pchoice');
  assert(r && r.n > 0 && /what Parseh chose/i.test(r.head) && r.top,
         `reader ${c}: over the entries, what Parseh chose in this sentence (${r && r.n} words): ${r && r.first.replace(/\n/g, ' / ')}`);
  assert(/chosen by:/.test(r.first), 'each with what chose it');
  const hasVoc = await page.evaluate(() => !!document.querySelector('#cloud .pchoice .pch-voc code'));
  assert(!hasVoc || r.buttons.includes('copy the vocabulary line'),
         hasVoc ? 'and its vocabulary line, to copy' : 'no vocabulary line was settled here, and no button offers one');
  console.log('    the bare look-up drawn first: ' + bareFirst + '; asked: ' + JSON.stringify(asked));
  await shot(page, 'panel-reader-1280-light-cloud');
  // the editor's sources: the same, with the two boxes it fills
  await page.click('#cloud .mkedit');
  await page.waitForSelector('#chbox:not([hidden])');
  if (!(await page.isVisible('#chside'))) await page.click('#chsrc');
  await page.waitForSelector('#chsrcbody .pchoice', {timeout: 60000});
  const e = await choiceOf(page, '#chsrcbody .pchoice');
  assert(e.top && (e.buttons[0] === '→ vocabulary' || e.buttons[0] === 'meaning →'),
         'the chunk editor\'s sources: first, with "→ vocabulary" and "meaning →": ' + e.buttons.join(', '));
  if (hasVoc || !URL0) {
    const before = await page.inputValue('#chvoc');
    const want = await page.evaluate(() => document.querySelector('#chsrcbody .pchoice .pch-voc code').textContent);
    await page.click('#chsrcbody .pchoice .pch-voc button');
    const after = await page.inputValue('#chvoc');
    assert(after.endsWith(want) && after !== before, `one click puts the line in the vocabulary box: «${want}»`);
  } else {
    const before = await page.inputValue('#chen');
    await page.locator('#chsrcbody .pchoice .pch-voc button', {hasText: 'meaning'}).first().click();
    assert((await page.inputValue('#chen')) !== before, 'one click puts the meaning in the meaning box');
  }
  await page.evaluate(() => document.querySelector('#chsrcbody .pchoice').scrollIntoView());
  await shot(page, 'panel-reader-1280-light-editor');
  await page.context().close();

  // the player's cloud and its edit column
  const p = await playerPage(1280, false);
  // the player's dictionary switch on (its header's "dictionary"), as a reader turns it on
  await p.evaluate(() => localStorage.setItem('yt_dict', '1'));
  await p.reload();
  await p.waitForSelector('#segs .seg');
  // the cloud's dictionary panel is for a phrase nobody has written a vocabulary line for: the first such
  // and of those, one the chooser has something for and one it has nothing for, asked of its door first
  const pick = await p.evaluate(async video => {
    const withVoc = new Set((await ParsehPlayer.vocab.chunks('all')).map(c => c.at.i + ':' + c.at.j));
    const out = {some: null, none: null, other: null};
    let tried = 0;
    for (const w of document.querySelectorAll('#segs .seg .w[data-j]')) {
      const sg = w.closest('.seg'), at = [+sg.dataset.i, +w.dataset.j];
      if (!w.textContent.trim() || withVoc.has(at[0] + ':' + at[1]) || tried++ > 40) continue;
      const j = await (await fetch('/youtube/api/choose', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({video, text: w.textContent.trim(), sentence: ''})})).json();
      if (j.choices.length && !out.some) out.some = at; else if (!out.other) out.other = at;
      if (!j.choices.length && !out.none) out.none = at;
      if (out.some && (out.none || out.other)) break;
    }
    return out;
  }, VIDEO);
  // the stand-in chooser has something for every phrase: one is then answered with nothing on its way to the page
  const empty = r => r.fulfill({json: {ok: true, choices: []}});
  if (!pick.none) { pick.none = pick.other; await p.route(/\/api\/choose$/, empty); }
  assert(pick.none, 'a phrase nobody has glossed, for the chooser to have nothing for');
  {
    const q0 = p.locator(`#segs .seg[data-i="${pick.none[0]}"] .w[data-j="${pick.none[1]}"]`).first();
    await q0.scrollIntoViewIfNeeded();
    const answer = p.waitForResponse(r => /\/api\/choose$/.test(r.url()), {timeout: 30000}).catch(() => null);
    await q0.hover();
    await p.waitForSelector('#cloud:not([hidden]) .dict .ddict', {timeout: 30000});
    await settled(answer, () => p.innerHTML('#cloud'), `player ${pick.none.join('.')}: the chooser`);
    assert(!(await p.$('#cloud .pchoice')), `player ${pick.none.join('.')}: the chooser has nothing here, and the cloud is as it was`);
    await shot(p, 'panel-player-1280-light-nothing');
    await p.mouse.move(1, 1);
    await p.unroute(/\/api\/choose$/, empty);
  }
  const [k, kj] = pick.some || [0, 0];
  const ph = p.locator(`#segs .seg[data-i="${k}"] .w[data-j="${kj}"]`).first();
  await ph.scrollIntoViewIfNeeded();
  await ph.hover();
  await p.waitForSelector('#cloud:not([hidden])');
  await p.waitForSelector('#cloud .pchoice', {timeout: 20000}).catch(async e => {
    throw Error(e.message + ' -- the cloud: ' + (await p.evaluate(() => document.querySelector('#cloud').innerHTML)).slice(0, 1500) +
                ' -- ' + errors.join(' | '));
  });
  const v = await choiceOf(p, '#cloud .dict > .pchoice');
  assert(v && v.n > 0 && /what Parseh chose/i.test(v.head) && v.top, `player ${k}: the cloud says it too: ${v && v.first.replace(/\n/g, ' / ')}`);
  await shot(p, 'panel-player-1280-light-cloud');
  await p.click('#cloud .mkedit');
  await p.waitForSelector('#cloud .eside', {state: 'attached'});
  if (await p.evaluate(() => document.querySelector('#cloud .eside').hidden)) await p.click('#cloud .esrc');
  await p.waitForSelector('#cloud .esrcbody .pchoice', {timeout: 60000});
  const ve = await choiceOf(p, '#cloud .esrcbody .pchoice');
  assert(ve.top && ve.buttons[0] === '→ vocabulary', 'the edit column: first, with "→ vocabulary"');
  const vline = await p.evaluate(() => document.querySelector('#cloud .esrcbody .pchoice .pch-voc code').textContent);
  assert(!/^\\/.test(vline), 'a video\'s line is plain text: ' + vline);
  await shot(p, 'panel-player-1280-light-editor');
  await p.context().close();
  // dark, and a phone's width: the cloud with it
  for (const [wd, dark, name] of [[390, false, 'panel-reader-390-light'], [390, true, 'panel-reader-390-dark'],
                                  [1280, true, 'panel-reader-1280-dark']]) {
    const q = await newPage(wd, dark);
    await q.goto(BASE + BOOK + '/reader/');
    await q.waitForFunction(() => typeof DICT === 'object' && DICT.ready, null, {timeout: 30000});
    await q.evaluate(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); });
    const x = q.locator(`.p1 [data-c="${c}"]`);
    await x.scrollIntoViewIfNeeded();
    if (wd < 600) await x.click(); else await x.hover();
    const got = await q.waitForSelector('#cloud .pchoice, .m-dsheet .pchoice', {timeout: CHOSEN_MS}).then(() => true, () => false);
    await shot(q, name);
    assert(got, `${name}: what Parseh chose is drawn`);
    await q.context().close();
  }
  // WHAT IS ASKED AS THE PAGE LOADS, ANSWERED LATE (a0.8.8): a cloud opened before the answer about the dictionary never
  // says there is none, and has it once the answer is here; nothing is said meanwhile of where a build can run
  for (const kind of ['reader', 'player']) {
    if (kind === 'player' && !pick.some) continue;
    const q = await newPage(1280, false);
    let go = null;
    const held = new Promise(r => { go = r; });
    await q.route(/lookup$/, async r => { if (/"about"/.test(r.request().postData() || '')) await held; await r.continue(); });
    await q.route(/__jobs\/where$/, async r => { await held; await r.continue(); });
    await q.addInitScript(() => { try { localStorage.setItem('yt_dict', '1'); } catch (_e) { /* */ } });
    await q.goto(BASE + (kind === 'reader' ? BOOK + '/reader/' : '/youtube/v/' + VIDEO + '/'));
    const x = q.locator(kind === 'reader' ? `.p1 [data-c="${c}"]` : `#segs .seg[data-i="${pick.some[0]}"] .w[data-j="${pick.some[1]}"]`).first();
    await x.waitFor();
    if (kind === 'reader') {
      await q.evaluate(() => { setHover(true); DICT.on = true; });
      await q.waitForFunction(() => document.querySelector('#buildwhere.pj-where'), null, {timeout: 20000});
      assert(!(await q.innerText('#buildwhere')), 'reader: the header says nothing, and keeps its height, while where a build can run is asked');
    }
    await x.scrollIntoViewIfNeeded(); await x.hover();
    await q.waitForSelector('#cloud:not([hidden])');
    assert(!/Set any of them up/.test(await q.textContent('#cloud')), `${kind}: an answer still to come about the dictionary is not said to be "none"`);
    go();
    const got = await q.waitForSelector('#cloud .pchoice', {timeout: 30000}).then(() => true, () => false);
    assert(got, `${kind}: and the cloud, open since before, has its dictionary when the answer is here`);
    await q.context().close();
  }
  // the player's cloud at a phone's width, dark: the phrase the chooser knows, tapped
  if (pick.some) {
    const q = await newPage(390, true);
    await q.addInitScript(() => { try { localStorage.setItem('yt_dict', '1'); } catch (_e) { /* */ } });
    await q.goto(BASE + '/youtube/v/' + VIDEO + '/');
    await q.waitForSelector('#segs .seg');
    const x = q.locator(`#segs .seg[data-i="${pick.some[0]}"] .w[data-j="${pick.some[1]}"]`).first();
    await x.scrollIntoViewIfNeeded();
    // a browser at a phone's width with a mouse: the phrase's cloud opens on a hover (a click seeks there)
    await x.hover();
    const got = await q.waitForSelector('#cloud .pchoice, .m-dsheet .pchoice', {timeout: CHOSEN_MS}).then(() => true, () => false);
    await shot(q, 'panel-player-390-dark');
    assert(got, 'panel-player-390-dark: what Parseh chose is drawn in the cloud on a phone\'s width, dark');
    await q.context().close();
  }
}

/* ---------------- f) the Vocabulary list: what Parseh chose for a word, on a press ---------------- */
async function vocabListCheck(page, open, name) {
  await page.evaluate(open);
  if (!(await page.waitForSelector('.vocab-wrap:not([hidden]) .vr', {timeout: 6000}).then(() => true, () => false))) {
    // a chapter with no line yet: the whole book or video
    const scopes = page.locator('.vocab-wrap .vocab-scope button', {hasText: /Whole/});
    if (await scopes.count()) await scopes.first().click();
    await page.waitForSelector('.vocab-wrap:not([hidden]) .vr', {timeout: 30000}).catch(async e => {
      throw Error(e.message + ' -- the list: ' + (await page.evaluate(() => (document.querySelector('.vocab-wrap') || {}).innerHTML || 'no .vocab-wrap')).slice(0, 1500) + ' ' + errors.join(' | '));
    });
  }
  const b = page.locator('.vocab-wrap .vr .vr-pch').first();
  await b.waitFor({timeout: 30000});
  assert(await b.count() === 1 && /what Parseh chose here/.test(await b.textContent()), `${name}: each word has "what Parseh chose here"`);
  await b.click();
  await page.waitForSelector('.vocab-wrap .vr .vr-pchoice, .vocab-wrap .vr .vr-pchnone', {timeout: 60000});
  const said = await page.evaluate(() => {
    const x = document.querySelector('.vocab-wrap .vr .vr-pchoice, .vocab-wrap .vr .vr-pchnone');
    return {kind: x.className, text: x.innerText, row: x.closest('.vr').querySelector('.vr-go').innerText};
  });
  assert(/vr-pch(oice|none)/.test(said.kind) && said.text.trim().length > 0, `${name}: pressed, for «${said.row.replace(/\n/g, ' ')}» it says: ${said.text.replace(/\n/g, ' / ').slice(0, 200)}`);
  await shot(page, name);
  return said;
}
async function vocabPart() {
  const page = await newPage(1280, false);
  await page.goto(BASE + BOOK + '/reader/');
  await page.waitForFunction(() => window.ParsehVocabReader && ParsehVocabReader.panel, null, {timeout: 30000});
  const r = await vocabListCheck(page, () => ParsehVocabReader.panel.open(), 'vocab-reader-1280-light');
  if (!URL0) assert(/vr-pchoice/.test(r.kind), 'the stand-in chooser has something for it: drawn under the word');
  await page.context().close();
  const p = await playerPage(1280, false);
  await p.waitForFunction(() => window.ParsehPlayer && ParsehPlayer.vocab, null, {timeout: 30000});
  await vocabListCheck(p, () => ParsehPlayer.vocab.panel().open(), 'vocab-player-1280-light');
  await p.context().close();
}

/* ---------------- g) a device in the app mode: it glosses nothing itself, and never OFFERS what it cannot get done ----
   (2c6db7db: Parseh's glossing sent to a paired computer that can do the pair).  The three cases, on one server whose
   paired computers the test says (tests/glossjob_harness.py --partner, config/fake-partner.json):
     a computer known that can gloss the pair   -> Parseh's way offered as "gloss on <the computer>" (at 390 the phone's
                                                   layer, which has that way alone and chooses nothing: part h)
     none known / the one known cannot do it    -> the LLM's way alone, exactly as before: no row, no Parseh part */
const PARTNERS = {able: [{name: 'Study computer', can: true, levels: ['dictionary']}],
                  unable: [{name: 'Study computer', can: false, levels: []}], none: []};
// the first chapter changed by `code` (X: lib/texwrite.py), and the reader built again
const rebuilt = code => helper('the book changed and its reader built again', PY, ['-c', String.raw`
import os, sys
sys.path[:0] = ['lib']
import texwrite as X
` + code + String.raw`
sys.path[:0] = ['tests']
import mobile_harness
from pathlib import Path
mobile_harness.built_reader(Path(sys.argv[1]))
`, BOOK_DIR], {cwd: root});
// the same late answer (part i) where the job is SENT: the paired computer is the test's word (nothing is sent), and so
// is its taking the job; the line that says it is sent stays
async function lateSent(page, tag, pick) {
  const job = {id: 'late1', kind: 'gloss', state: 'waiting', say: 'waiting for Study computer'};
  let give = null, told = 0;
  const held = new Promise(r => { give = r; });
  const state = async r => { if (told++) return r.fallback(); const a = await r.fetch(); await held; await r.fulfill({response: a}); };
  await page.route(/glossjob\/state$/, state);
  await page.route(/glossjob\/start$/, r => r.fulfill({json: {ok: true, lent: true, job}}));
  await page.route(/__jobs\/state\?id=late1/, r => r.fulfill({json: job}));
  const late = page.waitForResponse(r => /glossjob\/state$/.test(r.url()), {timeout: 120000});
  await page.evaluate(() => document.querySelector('#rgn').click());       // in the app its door is a row of the ⚙
  await until(() => told > 0, tag + ': the state asked as the sheet opens');
  await pick();
  await until(async () => !(await page.isDisabled('#rgowngo')), tag + ': a stretch picked');
  await page.tap('#rgowngo');
  const line = () => page.textContent('#rgownline');
  const sent = await until(async () => { const l = await line(); return l && !/^Sending/.test(l) && l; }, tag + ': said to be sent');
  give();
  await (await late).finished();
  const after = await still(line, tag + ': its line');
  check(after === sent, `${tag}: sent to a paired computer, the line stays through an answer of before the press: ${JSON.stringify([sent, after])}`);
  for (const u of [/glossjob\/state$/, /glossjob\/start$/, /__jobs\/state\?id=late1/]) await page.unroute(u);
}
async function appPart() {
  if (URL0) { skipped('the app mode', 'driven on the stand-in only, not at GLOSSJOB_URL'); return; }
  let withDict = false;
  try { withDict = [...Deno.readDirSync((Deno.env.get('GLOSSJOB_DATA') || root) + '/dict')].some(f => f.name.endsWith('.db')); } catch (_e) { /* none */ }
  const partners = which => { Deno.mkdirSync(TMP + '/config', {recursive: true});
                               Deno.writeTextFileSync(TMP + '/config/fake-partner.json', JSON.stringify(PARTNERS[which])); };
  partners('none');
  // the first part's tree, served again in the app's own mode (the launcher's own tree stays empty)
  const app = await startServer({harness: 'tests/glossjob_harness.py', ready: '/__version',
                                 args: ['serve', TMP, '{port}', '--fake=0.4', '--app', '--partner',
                                        ...(withDict ? ['--data', Deno.env.get('GLOSSJOB_DATA') || root, '--dict-only'] : [])]});
  const APP = app.base;
  try {
    const ctx = await browser.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, deviceScaleFactor: 2});
    await ctx.addCookies([{name: 'parseh_app_key', value: 'glossjob-test-key-0123456789abcdefghij', url: APP}]);
    await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, route => {
      if (route.request().url() === 'https://www.youtube.com/iframe_api') return route.fulfill({contentType: 'text/javascript', body: FAKE_YT});
      return route.abort();
    });
    const page = await ctx.newPage();
    page.on('pageerror', e => errors.push('app pageerror: ' + e.message));
    const doors = [];
    page.on('response', r => { if (/__glossjob\/|__choose$|\/api\/glossjob\/|\/api\/choose$/.test(r.url())) doors.push([r.url().split('/').slice(-2).join('/'), r.status()]); });
    // the reader, in the three cases (the none case last: the rest of the part goes on from it)
    const readerWay = () => page.evaluate(() => ({hidden: !document.querySelector('#rgwayrow') || document.querySelector('#rgwayrow').hidden,
      on: RGOWN.on, sends: !!RGOWN.sends, way: RGOWN.way, go: (document.querySelector('#rgowngo') || {}).textContent || '',
      own: document.documentElement.classList.contains('m-gloss-own'),
      job: document.querySelector('#rgnjob') ? document.querySelector('#rgnjob').textContent : ''}));
    for (const which of ['able', 'unable', 'none']) {
      partners(which);
      const told = page.waitForResponse(r => /__glossjob\/state$/.test(r.url()), {timeout: 20000});
      await page.goto(APP + BOOK + '/reader/');
      await page.waitForFunction(() => document.documentElement.hasAttribute('data-app'), null, {timeout: 20000});
      await page.waitForFunction(() => typeof RGOWN === 'object', null, {timeout: 20000});
      if (which === 'able') await page.waitForFunction(() => { const r = document.querySelector('#rgwayrow'); return r && !r.hidden &&
        (document.querySelector('#rgowngo') || {}).textContent.startsWith('gloss on '); }, null, {timeout: 20000}).catch(() => {});
      else await settled(told, readerWay, 'the reader, told what the paired computer can do');   // nothing may appear after that
      const w = await readerWay();
      if (which === 'able') {
        assert(!w.hidden && w.on && w.sends && /^gloss on /.test(w.go) && w.way === 'own' && w.own,
               'the reader, a paired computer that can gloss the pair: Parseh\'s way offered as "gloss on <the computer>" (the phone\'s layer has that way alone, part h): ' + JSON.stringify(w));
        await lateSent(page, 'the app\'s reader', async () => {
          const ss = (await openOutline(page)).locator('li.ol-s');
          await ss.nth(0).locator(':scope > .olr').click();
        });
      } else
        assert(w.hidden && !w.on && !w.sends && !w.own && !w.job,
               `the reader, ${which === 'none' ? 'no paired computer known' : 'the paired computer cannot gloss this pair'}: the LLM's way alone, no "who glosses", no job count: ` + JSON.stringify(w));
    }
    if (await page.evaluate(() => typeof DICT === 'object' && DICT.ready && DICT.words)) {
      await page.evaluate(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); });     // without the first, a tap opens no panel
      const c = await page.evaluate(() => { for (const el of document.querySelectorAll('.p1 [data-c]')) { const s = SRC[+el.dataset.c] || []; if (s[1] && !s[4]) return +el.dataset.c; } return -1; });
      if (c >= 0) {
        const answer = page.waitForResponse(r => /__choose$/.test(r.url()), {timeout: 20000});
        await page.locator(`.p1 [data-c="${c}"]`).tap();
        await page.waitForFunction(() => [...document.querySelectorAll('#cloud .dict > *, .m-dsheet .dict > *')].some(x => x.offsetParent), null, {timeout: 30000});
        await settled(answer, () => page.evaluate(() => [...document.querySelectorAll('#cloud, .m-dsheet')].map(x => x.innerHTML).join('')), 'the dictionary panel');
        const got = await answer;
        assert(!(await page.$('.pchoice')), 'the reader\'s dictionary panel: the bare look-up only' +
               ` (the door answered ${got.status()} with nothing)`);
      }
    }
    await shot(page, 'app-390-reader');
    // the list with a word in it, one chunk's vocabulary written for it: of an empty list "no button" says nothing
    const ch1 = BOOK_DIR + '/ch1.tex', bare = await Deno.readTextFile(ch1);
    await rebuilt(String.raw`
p = os.path.join(sys.argv[1], 'ch1.tex')
k = next(k for k, r in enumerate(X.read_chunks(p)) if r['macro'] != 'chp' and 'voc' in r['fields'])
X.edit_chunk(p, k, {'voc': '\\dw{کتاب}{} book'})
`);
    await page.goto(APP + BOOK + '/reader/');
    await page.waitForFunction(() => window.ParsehVocabReader && ParsehVocabReader.panel, null, {timeout: 30000});
    const mayAsk = page.waitForResponse(r => /__choose$/.test(r.url()), {timeout: 20000});      // asked at each opening
    await page.evaluate(() => ParsehVocabReader.panel.open());
    await page.waitForSelector('.vocab-wrap .vr', {timeout: 15000});
    await settled(mayAsk, () => page.innerHTML('.vocab-wrap'), 'the reader\'s list, told whether anybody can be asked');
    assert(!(await page.$('.vocab-wrap .vr-pch')), 'the Vocabulary list: no "what Parseh chose here", with no computer to ask');
    await Deno.writeTextFile(ch1, bare);
    await rebuilt('');
    // the player
    for (const which of ['able', 'unable', 'none']) {
      partners(which);
      const playerWay = () => page.evaluate(() => ({hidden: !document.querySelector('#rgwayrow') || document.querySelector('#rgwayrow').hidden,
        go: (document.querySelector('#rgowngo') || {}).textContent || '',
        llm: (document.querySelector('#rgwayllm') || {getAttribute: () => ''}).getAttribute('aria-pressed') === 'true',
        own: document.documentElement.classList.contains('m-gloss-own')}));
      const told = page.waitForResponse(r => /\/api\/glossjob\/state$/.test(r.url()), {timeout: 20000});
      await page.goto(APP + '/youtube/v/' + VIDEO + '/');
      await page.waitForSelector('#segs .seg');
      if (which === 'able') await page.waitForFunction(() => { const r = document.querySelector('#rgwayrow'); return r && !r.hidden &&
        (document.querySelector('#rgowngo') || {}).textContent.startsWith('gloss on '); }, null, {timeout: 20000}).catch(() => {});
      else await settled(told, playerWay, 'the player, told what the paired computer can do');   // nothing may appear after that
      const w = await playerWay();
      if (which === 'able') {
        assert(!w.hidden && /^gloss on /.test(w.go) && !w.llm && w.own,
               'the player, a paired computer that can gloss the pair: Parseh\'s way offered as "gloss on <the computer>" (the phone\'s layer has that way alone, part h): ' + JSON.stringify(w));
        await lateSent(page, 'the app\'s player', async () => { await pickCaption(page, 0); });
      } else
        assert(w.hidden && !w.own,
               `the player, ${which === 'none' ? 'no paired computer known' : 'the paired computer cannot gloss this pair'}: the LLM's way alone, no "who glosses": ` + JSON.stringify(w));
    }
    const mayAskP = page.waitForResponse(r => /\/api\/choose$/.test(r.url()), {timeout: 20000});
    await page.evaluate(() => window.ParsehPlayer && ParsehPlayer.vocab.panel() && ParsehPlayer.vocab.panel().open());
    await page.waitForSelector('.vocab-wrap .vr', {timeout: 15000});
    await settled(mayAskP, () => page.innerHTML('.vocab-wrap'), 'the player\'s list, told whether anybody can be asked');
    assert(!(await page.$('.vocab-wrap .vr-pch')), 'the player\'s Vocabulary list: no "what Parseh chose here", with no computer to ask');
    await shot(page, 'app-390-player');
    const bad = doors.filter(d => d[1] >= 500);
    assert(!bad.length, 'no door failed: ' + JSON.stringify(doors.slice(0, 8)));
    await ctx.close();
  } finally {
    await app.stop();
  }
}

/* ---------------- h) a device's browser: the stretch sheet, Parseh's way only, one switch ----------------
   The owner, 2026-12-25 ("I think you can follow the recommendation, if I later decide it's too strong we can always
   change this"): a device's browser (the mobile layer of a page a computer serves) offers "gloss a stretch" with
   Parseh's own way only; the job runs on the serving computer; the LLM's copy-and-paste way and every other writing
   door stay shut.  ONE switch (glossjob.DEVICE_BROWSER_STRETCH, said by the state as mobile_stretch): the open state,
   and beside it the shut one, the state answered with the switch off. */
async function devicePage(width, dark, shut) {
  const ctx = await browser.newContext({viewport: {width, height: 844}, colorScheme: dark ? 'dark' : 'light',
                                        hasTouch: true, isMobile: true});
  await ctx.addCookies([{name: 'parseh_mode', value: 'mobile', url: BASE}]);
  await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, route => {
    if (route.request().url() === 'https://www.youtube.com/iframe_api')
      return route.fulfill({contentType: 'text/javascript', body: FAKE_YT});
    return route.abort();
  });
  const sent = [];
  await ctx.route(/__glossjob\/|\/youtube\/api\/glossjob\//, async route => {
    const req = route.request();
    if (/\/(start|act)$/.test(req.url())) sent.push(JSON.parse(req.postData() || '{}'));
    if (shut && /\/state$/.test(req.url())) {
      const r = await route.fetch();
      const j = await r.json();
      j.mobile_stretch = false;
      return route.fulfill({response: r, json: j});
    }
    return route.continue();
  });
  const page = await ctx.newPage();
  await page.addLocatorHandler(page.locator('.pf-bar .pf-stay'), async l => { await l.click(); });
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  await page.addInitScript(t => { try { localStorage.setItem('parseh_theme', t); } catch (_e) { /* */ } }, dark ? 'dark' : 'light');
  page.on('load', () => page.evaluate(t => { try { localStorage.setItem('parseh_theme', t);
    if (window.ParsehPrefs) ParsehPrefs.themeChanged(t); if (window.Parseh && Parseh.theme) Parseh.theme.apply(); } catch (_e) { /* */ } },
    dark ? 'dark' : 'light').catch(() => {}));
  return {page, ctx, sent};
}
/* ---------------- i) the state asked as the sheet opens, answered after the press ----------------
   A fault of a0.8.7's (found 2026-12-29): that answer, of before the press, took the place of the job just started. The
   page showed the old job or none, followed the new one no more, and offered the press again.  Forced: the answer is
   held until the start's own is on the page.  The reader and the player, on the computer and in a device's browser. */
async function lateStatePart() {
  for (const kind of ['reader', 'player']) for (const width of [1280, 390]) {
    const tag = `${kind}-${width}`, book = kind === 'reader';
    const at = BASE + (book ? BOOK + '/reader/' : '/youtube/v/' + VIDEO + '/');
    const door = async (what, body) => (await (await fetch(book ? at + '__glossjob/' + what : BASE + '/youtube/api/glossjob/' + what,
      {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({video: VIDEO, layer: 'browser', ...body})})).json()).job;
    const was = await door('state', {});
    if (was) {
      if (was.state === 'running') await door('act', {task: was.id, do: 'stop'});
      await until(async () => { const j = await door('state', {}); return !j || j.state !== 'running'; }, tag + ': the job before it over', {ms: 60000});
      await door('act', {task: was.id, do: 'close'});
    }
    let page, ctx;
    if (width === 390) ({page, ctx} = await devicePage(390, false, false));
    else { page = book ? await newPage(1280, false) : await playerPage(1280, false); ctx = page.context(); }
    if (book || width === 390) await page.goto(at);
    await page.waitForFunction(own => { const r = document.querySelector('#rgwayrow'); return r && !r.hidden &&
      (!own || document.documentElement.classList.contains('m-gloss-own')); }, width === 390, {timeout: 20000});
    // the next state, which opening the sheet asks, is answered by the server at once and reaches the page at the end
    let give = null, told = 0;
    const held = new Promise(r => { give = r; });
    await page.route(/glossjob\/state$/, async r => {
      if (told++) return r.fallback();
      const a = await r.fetch(); await held; await r.fulfill({response: a});
    });
    const late = page.waitForResponse(r => /glossjob\/state$/.test(r.url()), {timeout: 120000});
    await page.click('#rgn');
    await until(() => told > 0, tag + ': the state asked as the sheet opens');
    if (width !== 390) await page.click('#rgwayown');
    if (await page.isVisible('#rgregloss')) await page.check('#rgregloss');
    if (book) {
      const ss = (await openOutline(page)).locator('li.ol-s');
      await ss.nth(0).locator(':scope > .olr').click();
      await ss.nth(3).locator(':scope > .olr').click({modifiers: ['Shift']});
    } else { await pickCaption(page, 0); await pickCaption(page, 3); }
    await jobUntil(page, async () => !(await page.isDisabled('#rgowngo')), tag + ': a stretch picked');
    const started = page.waitForResponse(r => /glossjob\/start$/.test(r.url()), {timeout: 60000});
    await page.click('#rgowngo');
    const id = (await (await started).json()).job.id;
    const line = () => page.textContent('#rgownline');
    await jobUntil(page, async () => /Starting|Glossing/.test(await line()), tag + ': the job on the page');
    give();
    await (await late).finished();
    // every look the page has had since: the job's line never goes away, and is followed to the end
    const seen = [];
    await jobUntil(page, async () => { seen.push((await line()).split('\n')[0]); return !seen.at(-1) || /^(Done|Stopped)|nothing has been written/.test(seen.at(-1)) ||
      await page.isVisible('#rgownconfirm'); }, tag + ': the job followed');
    check(seen.every(x => x), `${tag}: an answer of before the press, come after it, leaves the job just started on the page: ${JSON.stringify([...new Set(seen)])}`);
    const end = await door('state', {});
    check(end.id === id && end.state !== 'running' && end.done === end.total, `${tag}: and the page follows it to its end: ${end.state}, ${end.done} of ${end.total}`);
    await ctx.unrouteAll({behavior: 'ignoreErrors'}); await ctx.close();
  }
}
async function deviceBrowserPart() {
  for (const dark of [false, true]) {
    const tag = `device-390-${dark ? 'dark' : 'light'}`;
    // the reader, open
    {
      const {page, ctx, sent} = await devicePage(390, dark, false);
      await page.goto(BASE + BOOK + '/reader/');
      await jobUntil(page, () => page.evaluate(() => document.documentElement.dataset.mode === 'mobile' &&
                                            typeof RGOWN === 'object' && RGOWN.on), 'the page in the mobile layer, the state read');
      assert(await page.isVisible('#rgn'), tag + ' reader: "gloss a stretch" is in the header');
      await page.tap('#rgn');
      await page.waitForSelector('#rgbox', {state: 'visible'});
      assert(!(await page.isVisible('#rgwayrow')) && await page.isVisible('#rgownrow') &&
             !(await page.isVisible('#rgpromptrow')) && !(await page.isVisible('#rgansrow')),
             tag + ' reader: the sheet has Parseh\'s way alone, no prompt, no answer, no choice of way');
      const w = await wordsOf(page, '#rgbox');
      assert(!LLM_WORDS.test(w), tag + ' reader: no line of it speaks of a prompt or an answer');
      const wide = await page.evaluate(() => document.documentElement.scrollWidth);
      assert(wide <= 390, `${tag} reader: nothing sideways (${wide})`);
      const ch = await openOutline(page);
      const ss = ch.locator('li.ol-s');
      await ss.nth(0).locator(':scope > .olr').click();
      await ss.nth(Math.min(1, (await ss.count()) - 1)).locator(':scope > .olr').click({modifiers: ['Shift']});
      if (await page.isVisible('#rgregloss')) await page.check('#rgregloss');
      await jobUntil(page, async () => !(await page.isDisabled('#rgowngo')), 'a stretch picked');
      await shot(page, tag + '-reader-sheet');
      const old = await jobId(page);
      await page.tap('#rgowngo');
      await jobUntil(page, async () => sent.length > 0, 'the press sent to the computer');
      // the job of THIS press: one of an earlier part, done, may be on the book
      await jobUntil(page, async () => { const j = await jobOf(page); return j && (await jobId(page)) !== old && (j.done >= 1 || j.state !== 'running'); },
                  'the job on the computer under way');
      assert(sent.some(b => b.layer === 'mobile'), tag + ' reader: the start says it came from the mobile layer');
      await shot(page, tag + '-reader-job');
      // the page's next look at the job may take the button away between the two calls: whether it is over is asked below
      for (const [seen, press] of [['#rgownconfirm', '#rgownclose'], ['#rgownstop', '#rgownstop']])
        if (await page.isVisible(seen)) { await page.tap(press, {timeout: 3000}).catch(() => {}); break; }
      await jobUntil(page, async () => { const j = await jobOf(page); return !j || j.state !== 'running'; }, 'the job stopped');
      // the page's next look at the job may take the button away between the two calls: a tap then waits 30 s for it
      if (await page.isVisible('#rgownclose')) await page.tap('#rgownclose', {timeout: 3000}).catch(() => {});
      // the other writing doors stay shut
      assert(!(await page.isVisible('#chpen')) && !(await page.isVisible('#narr')) && !(await page.isVisible('#fold')),
             tag + ' reader: every other writing door stays shut');
      await ctx.unrouteAll({behavior: 'ignoreErrors'}); await ctx.close();
    }
    // the reader, shut: the state says the switch is off
    {
      const {page, ctx} = await devicePage(390, dark, true);
      await page.goto(BASE + BOOK + '/reader/');
      await jobUntil(page, () => page.evaluate(() => typeof RGOWN === 'object' && RGOWN.on), 'the state read');
      await frames(page);                       // the door is drawn, or not, in the task that sets RGOWN.on
      assert(!(await page.isVisible('#rgn')), tag + ' reader, shut: no "gloss a stretch"');
      await page.evaluate(() => rgOpen(true));
      await frames(page);
      assert(!(await page.isVisible('#rgbox')), tag + ' reader, shut: the sheet does not show even when opened');
      await ctx.unrouteAll({behavior: 'ignoreErrors'}); await ctx.close();
    }
    // the player, open
    {
      const {page, ctx, sent} = await devicePage(390, dark, false);
      await page.goto(BASE + '/youtube/v/' + VIDEO + '/');
      await page.waitForSelector('#segs .seg');
      await jobUntil(page, () => page.evaluate(() => typeof OWN === 'object' ? OWN.on : document.querySelector('#rgwayrow') &&
                                            document.documentElement.classList.contains('m-gloss-own')), 'the player\'s state read');
      assert(await page.isVisible('#rgn'), tag + ' player: "gloss a stretch" is in the header');
      await page.tap('#rgn');
      await page.waitForSelector('#rgpanel', {state: 'visible'});
      assert(!(await page.isVisible('#rgwayrow')) && await page.isVisible('#rgownpart') && !(await page.isVisible('#rgllmpart')),
             tag + ' player: the panel has Parseh\'s way alone');
      const wide = await page.evaluate(() => document.documentElement.scrollWidth);
      assert(wide <= 390, `${tag} player: nothing sideways (${wide})`);
      await pickCaption(page, 0);
      await pickCaption(page, 1);
      await jobUntil(page, async () => !(await page.isDisabled('#rgowngo')), 'two captions picked');
      await shot(page, tag + '-player-panel');
      await page.tap('#rgowngo');
      await jobUntil(page, async () => sent.length > 0, 'the press sent to the computer');
      await jobUntil(page, async () => /Starting|Glossing|Done|Stopped|replace/i.test(await page.textContent('#rgownline')), 'the job under way');
      assert(sent.some(b => b.layer === 'mobile'), tag + ' player: the start says it came from the mobile layer');
      await shot(page, tag + '-player-job');
      if (await page.isVisible('#rgownstop')) await page.tap('#rgownstop', {timeout: 3000}).catch(() => {});
      await jobUntil(page, async () => !(await page.isVisible('#rgownstop')), 'the job over');
      if (await page.isVisible('#rgownclose')) await page.tap('#rgownclose', {timeout: 3000}).catch(() => {});
      await ctx.unrouteAll({behavior: 'ignoreErrors'}); await ctx.close();
    }
    // the player, shut
    {
      const {page, ctx} = await devicePage(390, dark, true);
      const told = page.waitForResponse(r => /\/api\/glossjob\/state$/.test(r.url()), {timeout: 20000});
      await page.goto(BASE + '/youtube/v/' + VIDEO + '/');
      await page.waitForSelector('#segs .seg');
      await settled(told, () => page.isVisible('#rgn'), 'the player, told the switch is off');
      assert(!(await page.isVisible('#rgn')), tag + ' player, shut: no "gloss a stretch"');
      await ctx.unrouteAll({behavior: 'ignoreErrors'}); await ctx.close();
    }
  }
}

try {
  if (!ONLY || ONLY === 'app') {
    console.log('g) a device in the app mode');
    await appPart();
  }
  if (!ONLY || ONLY === 'panel') {
    console.log('e) the vocabulary tools');
    await panelPart();
  }
  if (!ONLY || ONLY === 'addbook') {
    console.log('d) adding a book');
    await addBookPart();
  }
  if (!ONLY || ONLY === 'add') {
    console.log('c) adding a video');
    await addVideoPart();
  }
  if (!ONLY || ONLY === 'video') {
    console.log('b) the player');
    await playerPart();
  }
  if (!ONLY || ONLY === 'book') {
    console.log('a) the reader');
    await readerPart();
    console.log("a') a re-gloss");
    await reglossPart();
  }
  if (!ONLY || ONLY === 'book' || ONLY === 'vocab') {
    console.log('f) the Vocabulary list');
    await vocabPart();
  }
  if (!ONLY || ONLY === 'device') {
    console.log("h) a device's browser");
    await deviceBrowserPart();
  }
  if (!ONLY || ONLY === 'late') {
    console.log('i) a state asked before the press, answered after it');
    await lateStatePart();
  }
  const bad = errors.filter(e => !/favicon|__offline|sw\.js/.test(e));
  assert(!bad.length, 'no page threw or logged an error' + (bad.length ? ': ' + bad.join(' | ') : ''));
} finally {
  await browser.close();
  if (proc) await proc.stop();
}
done();
