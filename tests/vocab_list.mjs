// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { startServer } from './lib/server.mjs';
import { small } from './lib/targets.mjs';
import { assert, done, eq, failed, sleep, until } from './lib/check.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/vocab_list.mjs
//      VOCAB_SHOTS=<dir> saves the screenshots; VOCAB_ONLY=a,c runs those scenes alone
//
// THE VOCABULARY LIST (a0.6.3, TO-DO 11.14): lib/vocab.js, lib/vocab-reader.js, the
// player's side in youtube/lib/player.js -- DRIVEN in a browser on the REAL hub
// (serve.main on a temporary toolbox, tests/vocab_harness.py), asserting what is
// DRAWN (where it is on the screen, what is under a point of it), not only what is
// in the DOM.
//
//  a) A BOOK ON A COMPUTER (the Persian book of three chapters, the second and third
//     fetched when wanted): the door, the panel at the right with the page live
//     beside it, This chapter / Whole book, one row per word with its count, right to
//     left; a click goes to the word's first place and the next click to the next, into
//     a chapter not yet fetched; the three orders; the filter; Copy (the clipboard's
//     own text); Test myself; Print; the V key and Esc; one panel on the right at a time;
//     the cards one after another, with the word's own romanisation and meaning.
//  b) EVERY MINI BOOK (twelve languages): the list drawn, the words in their
//     language's code and direction, a verb with the language's own two labels, and the
//     same words and counts as the computer's own reading of the sources (GET __vocab).
//  c) A VIDEO: a Persian one in the books' macros (one word written two ways, a verb
//     with two meanings), Whole video / Up to here, a click to a caption and the next;
//     an Arabic one; and videos whose lines are PLAIN TEXT (a0.6.3 G6), Persian and
//     Italian: the words cut by the line's shape, drawn with their romanisation, a verb
//     with its stems, a plain and a macro spelling of one word one row, and the line it
//     cannot read counted in the status line.
//  d) A PHONE at 390x844 with a finger: no door in the header, the gear's row, the
//     sheet from the foot, a tap on a word takes the sheet down and shows the place,
//     the back gesture closes it; and nothing sideways at 320.
//  e) NOTHING WENT WRONG: no page error, no server traceback, config/ as it was.
//  (a0.8.5) c) also: the video's door drawn in the header at 1024, 1280, 1440 and 1920px, the header no
//     taller and no longer for it, «move text» drawn as well; d) the gear's row in the first theme (Levels &
//     reading, Watching & reading), not Interface, and a video on a phone; f) a video with no vocabulary
//     line says so and what gives it some, on a computer and a phone, and a sound has the door and the list.
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('VOCAB_SHOTS') || '';
const td = new TextDecoder();
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36';

const configBefore = (await run(PY, ['-c', OWN])).out;
let MADE = null;
const hub = await startServer({harness: 'tests/vocab_harness.py', args: ['serve', '{tree}', '{port}'], ready: '/__activity', ms: 90000,
  build: async tree => {
    const built = await run(PY, ['tests/vocab_harness.py', 'build', tree]);
    if (built.code) throw Error('the toolbox could not be built:\n' + built.err + built.out);
    MADE = JSON.parse(built.out.trim().split('\n').pop());
  }});
const FA = MADE.multi_fa;
const B = hub.base;
await until(async () => { const r = await fetch(B + '/__activity'); await r.body?.cancel(); return r.ok; }, 'the hub to answer /__activity', {ms: 90000});
const LANGS = JSON.parse((await run(PY, ['-c', 'import sys,json;sys.path.insert(0,"lib");import languages;print(json.dumps({c: languages.get(c).as_json() for c in languages.CODES}))'])).out);

// what the pages log that is not a fault of this: the translation model's meta files and the fonts this tree has none of
const KNOWN = [/\/mt\/(en-en|engine)\/meta\.json/, /Failed to load resource: the server responded with a status of 404/];
const errors = [];
function watch(page, label) {
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
}
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`});
  console.log('  shot', `${SHOTS}/${name}.png`);
}
const ONLY = (Deno.env.get('VOCAB_ONLY') || '').split(',').filter(Boolean);
async function scene(name, fn) {
  if (ONLY.length && !ONLY.some(o => name.startsWith(o + ')'))) return;
  console.log(name);
  try { await fn(); }
  catch (e) { const said = String(e && e.stack || e).split('\n').slice(0, 4).join(' | '); failed(name + ' -- ' + said); }
}

let browser, failure;
async function ctxOf(kind) {
  const phone = kind === 'phone';
  const opts = phone ? {viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: ANDROID}
    : {viewport: {width: 1280, height: 800}};
  const ctx = await browser.newContext({...opts, serviceWorkers: 'block', permissions: ['clipboard-read', 'clipboard-write']});
  await ctx.addCookies([{name: 'parseh_mode', value: phone ? 'mobile' : 'browser', url: B}]);
  return ctx;
}
async function openReader(ctx, path, label = 'reader') {
  const page = await ctx.newPage();
  watch(page, label);
  await page.goto(B + path);
  await page.waitForFunction(() => window.ParsehVocabReader && ParsehVocabReader.panel && window.ParsehVocline && ParsehVocline.entries,
                             null, {timeout: 25000});
  await sleep(350);                      // the reader puts the reading place back a moment after it loads
  if (await page.$('.pf-bar')) await page.click('.pf-stay');
  return page;
}
async function openVideo(ctx, id, label = 'video') {
  const page = await ctx.newPage();
  watch(page, label);
  await page.goto(B + `/youtube/v/${id}/`);
  await page.waitForFunction(() => window.ParsehPlayer && ParsehPlayer.vocab && ParsehPlayer.vocab.panel() &&
                             document.querySelectorAll('#segs .seg .w').length > 0, null, {timeout: 30000});
  await page.waitForFunction(() => ParsehPlayer.ready(), null, {timeout: 25000});
  await sleep(300);
  return page;
}
const isOpen = page => page.evaluate(() => !!document.querySelector('.vocab-wrap:not([hidden]) .vocab-panel'));
async function openList(page) {
  if (!(await isOpen(page))) await page.click('.vocab-btn');
  await page.waitForSelector('.vocab-wrap:not([hidden]) .vocab-panel');
  await page.waitForFunction(() => !/reading/.test(document.querySelector('.vocab-wrap .lp-status').textContent));
}
// the rows as they are DRAWN: the word's text, the count, the meaning
const rows = page => page.evaluate(() => [...document.querySelectorAll('.vocab-wrap .vr')].map(li => ({
  word: li.querySelector('.vr-w').textContent, n: li.querySelector('.vr-n').textContent,
  mean: (li.querySelector('.vr-mean') || {}).textContent ?? null})));
const words = async page => (await rows(page)).map(r => r.word + ' ' + r.n);
// a button by its own words, inside the panel
const tool = (page, text) => page.locator('.vocab-wrap .lp-tools button', {hasText: text}).first();
// what was lit by the last jump: the chunk numbers of the elements wearing the flash, and whether one of them is on the screen
const lit = page => page.evaluate(() => {
  const els = [...document.querySelectorAll('.later-flash')];
  const shown = els.filter(e => e.getClientRects().length).map(e => e.getBoundingClientRect());
  const head = document.querySelector('header'), top = head ? head.getBoundingClientRect().bottom : 0;
  return {c: [...new Set(els.map(e => +(e.closest('[data-c]') || e).getAttribute('data-c')))],
          seen: shown.some(r => r.top >= top - 2 && r.bottom <= innerHeight + 2 && r.height > 0)};
});
// the panel where a person sees it: inside the window, and what is at the middle of a row is that row
const drawn = page => page.evaluate(() => {
  const box = document.querySelector('.vocab-wrap:not([hidden]) .vocab-panel');
  if (!box) return null;
  const r = box.getBoundingClientRect(), row = document.querySelector('.vocab-wrap .vr-go');
  const rr = row ? row.getBoundingClientRect() : null;
  const hit = rr ? document.elementFromPoint(rr.left + rr.width / 2, rr.top + rr.height / 2) : null;
  return {left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), bottom: Math.round(r.bottom),
          w: innerWidth, h: innerHeight, rowHit: !!(hit && row.contains(hit)),
          sideways: box.scrollWidth - box.clientWidth, page: document.documentElement.scrollWidth - innerWidth};
});

try {
browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});

/* ====== a) a book on a computer ====== */
await scene('a) a book of three chapters, on a computer', async () => {
  const ctx = await ctxOf('desk'), page = await openReader(ctx, FA, 'multi-fa');
  const door = await page.locator('.vocab-btn').boundingBox();
  assert(door && door.y >= 0 && door.y + door.height <= 120, 'the door «vocabulary» is drawn in the header');
  eq(await page.evaluate(() => document.querySelector('.later-btn').nextElementSibling.classList.contains('vocab-btn')), true,
     'it stands beside «⚑ later»');
  await openList(page);
  const d = await drawn(page);
  assert(d.right === d.w && d.left >= d.w - 421 && d.top >= 60 && d.bottom <= d.h && d.rowHit,
         `the panel is drawn at the right of the window and its first row is what is under its middle (${JSON.stringify(d)})`);
  // the page beside it is live: what is at a point of the text is the text, not a backdrop
  const textHit = await page.evaluate(() => { const e = document.elementFromPoint(300, 400); return !!(e && e.closest('main')); });
  eq(textHit, true, 'the page beside the panel is not covered: a point of the text is the text');
  eq(await page.evaluate(() => [...document.querySelectorAll('.vocab-scope .lp-sc')].map(b => b.textContent + (b.getAttribute('aria-pressed') === 'true' ? '*' : ''))),
     ['This chapter*', 'Whole book'], 'it opens on This chapter, beside Whole book');
  eq(await words(page), ['جا ×10', 'تر ×1', 'مثل ×1', 'سال ×1'], 'chapter 1: four words, as they come, each with its count');
  eq((await rows(page)).map(r => r.mean), ['place', 'wet', 'like', 'year'], 'each with its meaning');
  const rtl = await page.evaluate(() => {
    const h = document.querySelector('.vocab-wrap .vr-head'), w = h.querySelector('.vr-w').getBoundingClientRect(),
          r = h.querySelector('.vr-rom').getBoundingClientRect();
    return {dir: h.getAttribute('dir'), lang: h.querySelector('.vr-w').getAttribute('lang'), wordRight: w.right > r.right};
  });
  eq(rtl, {dir: 'rtl', lang: 'fa', wordRight: true}, 'the word runs right to left, in its own language, at the right with its romanisation after it');
  await shot(page, 'a-panel');

  // a click goes to the first place; the next click to the next
  await page.locator('.vocab-wrap .vr-go').first().click();
  let l = await until(async () => { const x = await lit(page); return x.c.length && x; }, 'the first place lit', {ms: 6000});
  eq(l, {c: [0], seen: true}, 'جا: the first click lights chunk 0, on the screen');
  await page.locator('.vocab-wrap .vr-go').first().click();
  l = await until(async () => { const x = await lit(page); return x.c[0] === 4 && x; }, 'the next place lit', {ms: 6000});
  eq(l, {c: [4], seen: true}, 'the second click lights the next place, chunk 4');
  assert(await isOpen(page), 'and the panel stays open beside the text on a computer');
  assert(/place 2 of 10/.test(await page.locator('.vocab-wrap .lp-status').textContent()), 'the status says which place of how many');

  // the whole book, and a word's third place in a chapter the page has not fetched yet
  eq(await page.evaluate(() => !!document.querySelector('section.chapter[data-ch="2"][data-part]')), true, 'chapter 3 has not been fetched');
  await tool(page, 'Whole book').click();
  await page.waitForFunction(() => /×30/.test(document.querySelector('.vocab-wrap .vr-n').textContent));
  eq(await words(page), ['جا ×30', 'تر ×3', 'مثل ×3', 'سال ×3'], 'the whole book: the same words, three chapters\' counts');
  const tar = page.locator('.vocab-wrap .vr-go').nth(1);
  for (const want of [1, 41, 81]) {
    await tar.click();
    l = await until(async () => { const x = await lit(page); return x.c[0] === want && x; }, 'chunk ' + want, {ms: 8000});
    eq(l, {c: [want], seen: true}, `تر: a click lights chunk ${want}, on the screen`);
  }
  eq(await page.evaluate(() => !document.querySelector('section.chapter[data-ch="2"][data-part]')), true, 'chapter 3 was fetched to show it');
  await tar.click();
  l = await until(async () => { const x = await lit(page); return x.c[0] === 1 && x; }, 'round again', {ms: 6000});
  eq(l.c, [1], 'and the fourth click goes round to the first place again');

  // This chapter follows the reading place, which the jump to chapter 3 moved
  await tar.click(); await tar.click();
  await until(async () => (await lit(page)).c[0] === 81, 'back in chapter 3', {ms: 6000});
  await tool(page, 'This chapter').click();
  await page.waitForFunction(() => /×10/.test(document.querySelector('.vocab-wrap .vr-n').textContent));
  await page.locator('.vocab-wrap .vr-go').first().click();
  l = await until(async () => { const x = await lit(page); return x.c[0] === 80 && x; }, 'chapter 3\'s first', {ms: 6000});
  eq(l.c, [80], 'This chapter is now chapter 3, where the reading place went: جا\'s first place there is chunk 80');

  // the three orders
  await tool(page, 'A–Z').click();
  eq(await words(page), ['تر ×1', 'جا ×10', 'سال ×1', 'مثل ×1'], 'A–Z in the Persian alphabet (ت ج س م)');
  await tool(page, 'Most frequent').click();
  eq((await words(page))[0], 'جا ×10', 'Most frequent: جا first');
  await tool(page, 'As they come').click();

  // the filter: a word, a romanisation, a meaning
  const filter = async (text, want, what) => {
    await page.fill('.vocab-find', text);
    eq((await rows(page)).map(r => r.word), want, what);
  };
  await filter('sāl', ['سال'], 'the filter finds a romanisation');
  await filter('wet', ['تر'], 'and a meaning');
  await filter('جا', ['جا'], 'and a word');
  await filter('nothing like it', [], 'and nothing where nothing matches');
  assert(/0 words of 4 match/.test(await page.locator('.vocab-wrap .lp-status').textContent()), 'which the status says');
  await filter('', ['جا', 'تر', 'مثل', 'سال'], 'emptied, everything again');

  // Copy: the clipboard's own text
  await page.evaluate(() => navigator.clipboard.writeText('before'));
  await tool(page, 'Copy').click();
  await until(async () => (await page.evaluate(() => navigator.clipboard.readText())) !== 'before', 'the clipboard', {ms: 4000});
  eq(await page.evaluate(() => navigator.clipboard.readText()), 'جا\tjā\tplace\nتر\ttar\twet\nمثل\tmesl\tlike\nسال\tsāl\tyear\n',
     'Copy puts the words on the clipboard as a table: word, romanisation, meaning');

  // Test myself
  await tool(page, 'Test myself').click();
  eq(await page.evaluate(() => [document.querySelectorAll('.vocab-wrap .vr-mean').length, document.querySelectorAll('.vocab-wrap .vr-show').length]),
     [0, 4], 'Test myself hides every meaning behind a button');
  await page.locator('.vocab-wrap .vr-show').nth(1).click();
  eq((await rows(page)).map(r => r.mean), [null, 'wet', null, null], 'and a tap shows that word\'s meaning alone');
  await tool(page, 'Test myself').click();

  // Print: the list alone, as a table
  await page.evaluate(() => { window.__printed = null; window.print = () => {
    const t = document.querySelector('.vocab-print');
    window.__printed = {rows: t ? t.querySelectorAll('tr').length : 0, on: document.documentElement.classList.contains('vocab-printing'),
                        first: t ? t.querySelector('tr').innerText.replace(/\s+/g, ' ') : ''};
  }; });
  await tool(page, 'Print').click();
  const printed = await until(() => page.evaluate(() => window.__printed), 'the print', {ms: 3000});
  eq([printed.rows, printed.on, /جا/.test(printed.first) && /place/.test(printed.first)], [4, true, true],
     'Print prints a table of the four words, the page itself put away for it');

  // the V key and Esc, and one panel on the right at a time
  await page.keyboard.press('Escape');
  eq(await isOpen(page), false, 'Esc closes it');
  await page.mouse.move(300, 400);
  await page.keyboard.press('v');
  await page.waitForSelector('.vocab-wrap:not([hidden]) .vocab-panel');
  assert(true, 'V opens it');
  await page.click('.later-btn');
  await page.waitForSelector('.lp-wrap:not(.vocab-wrap):not([hidden])');
  eq(await isOpen(page), false, 'opening Review later closes it: one panel on the right at a time');
  await page.click('.vocab-btn');
  await page.waitForSelector('.vocab-wrap:not([hidden]) .vocab-panel');
  eq(await page.evaluate(() => !!document.querySelector('.lp-wrap:not(.vocab-wrap):not([hidden])')), false, 'and the other way round');

  // the cards, one after another, from the reader's own sheet
  await tool(page, 'Make cards one after another').click();
  await page.waitForSelector('#anki:not([hidden]) .lq-strip');
  const sheet = await page.evaluate(() => ({fa: AN.fa.value, tr: AN.tr.value, en: AN.en.value,
                                             strip: document.querySelector('#anki .lq-n').textContent}));
  eq(sheet, {fa: 'جا', tr: 'jā', en: 'place', strip: 'item 1 of 4'},
     'the card sheet opens on the first word, with its own romanisation and meaning, «item 1 of 4»');
  await page.click('#anki .lq-skip');
  await page.waitForFunction(() => /item 2 of 4/.test((document.querySelector('#anki .lq-n') || {}).textContent || ''));
  eq(await page.evaluate(() => AN.fa.value), 'تر', 'Skip opens the next word');
  await page.click('#anki .lq-stop');
  await page.waitForFunction(() => document.getElementById('anki').hidden);
  assert(true, 'Stop ends it');
  await ctx.close();
});

/* ====== b) every mini book ====== */
await scene('b) every mini book, in every language', async () => {
  const ctx = await ctxOf('desk');
  for (const [code, path] of Object.entries(MADE.readers)) {
    const page = await openReader(ctx, path, 'mini-' + code);
    await openList(page);
    const L = LANGS[code];
    const got = await page.evaluate(() => [...document.querySelectorAll('.vocab-wrap .vr')].map(li => ({
      key: li.getAttribute('data-key'), n: +li.querySelector('.vr-n').textContent.slice(1),
      lang: li.querySelector('.vr-w').getAttribute('lang'), dir: li.querySelector('.vr-head').getAttribute('dir'),
      head: li.querySelector('.vr-head').textContent})));
    // the computer's own reading of the same sources, cut by texparse.voc_entries
    const r = await fetch(B + path.replace(/reader\/$/, '__vocab'));
    const j = await r.json();
    const want = new Map();
    for (const c of j.chunks) for (const e of c.entries) want.set(e.key, (want.get(e.key) || 0) + 1);
    eq(got.map(g => [g.key, g.n]), [...want.entries()], `${code}: the list holds the words and counts the computer reads from the sources (${got.length} words)`);
    assert(got.every(g => g.lang === code && g.dir === L.dir), `${code}: every word in its language (${code}) and direction (${L.dir})`);
    if (j.chunks.some(c => c.entries.some(e => e.kind === 'vb' && e.head.length > 2))) {
      const labels = L.vb_labels;
      assert(got.some(g => labels.some(lab => g.head.includes(lab))), `${code}: a verb is drawn with its stems and the language's own labels (${labels.join(', ')})`);
    }
    const d = await drawn(page);
    assert(d.rowHit && d.sideways <= 1, `${code}: the panel is drawn, its first row in reach, and nothing in it runs sideways (${JSON.stringify(d)})`);
    await page.close();
  }
  await ctx.close();
});

/* ====== c) videos ====== */
await scene('c) a video', async () => {
  const ctx = await ctxOf('desk'), page = await openVideo(ctx, MADE.fa_macro, 'fa-video');
  // THE DOOR AT EVERY WIDTH A COMPUTER LAYOUT IS DRAWN AT (a0.8.5): drawn (what is at its middle is the door),
  // and the header no taller for it -- what the header is with neither the door nor «move text» is the measure,
  // since under 1760px both are on the title's line; «move text» is drawn there too, a click away
  for (const w of [1024, 1280, 1440, 1920]) {
    await page.setViewportSize({width: w, height: 800});
    await page.evaluate(() => ParsehPlayer.vocab.fit && ParsehPlayer.vocab.fit());
    await sleep(150);
    const head = await page.evaluate(() => {
      const b = document.querySelector('header .vocab-btn'), rf = document.getElementById('reflow'), hd = document.querySelector('header');
      const at = e => { const r = e.getBoundingClientRect(); if (!r.width) return false; const x = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!x && e.contains(x); };
      const lines = () => { const ys = []; for (const e of hd.children) { if (!e.getClientRects().length || e.classList.contains('sp')) continue; const r = e.getBoundingClientRect(), c = r.top + r.height / 2; if (!ys.some(y => Math.abs(y - c) < 12)) ys.push(c); } return ys.length; };
      const h = Math.round(hd.getBoundingClientRect().height), n = lines(), door = at(b), move = at(rf);
      b.style.display = 'none'; rf.style.display = 'none';
      const without = Math.round(hd.getBoundingClientRect().height), n0 = lines();
      b.style.display = ''; rf.style.display = '';
      return {door, move, h, without, n, n0, word: b.querySelector('.vb-word').getClientRects().length > 0};
    });
    assert(head.door && head.word && head.h === head.without && head.n === head.n0,
           `at ${w}px the door «vocabulary» is drawn in the header, and the header is no taller and no longer for it (${head.h}px and ${head.n} lines, ${head.without}px and ${head.n0} without it)`);
    assert(head.move, `at ${w}px «move text» is drawn in the header too`);
  }
  await page.setViewportSize({width: 1280, height: 800});
  await sleep(150);
  // the door opens the list, and so does the gear's row, first in its first theme (Watching & reading)
  await page.click('header .vocab-btn');
  await page.waitForSelector('.vocab-wrap:not([hidden]) .vocab-panel');
  assert(true, 'the header\'s door opens the list at 1280px');
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => document.querySelector('.vocab-wrap').hidden);
  await page.locator('[data-parseh-gear]').first().click();
  await page.evaluate(() => ParsehGear.mounted().open('watching'));
  const gearRow = page.locator('button.pg-action', {hasText: 'Vocabulary'}).first();
  await gearRow.waitFor({state: 'visible', timeout: 6000});
  await gearRow.click();
  await page.waitForSelector('.vocab-wrap:not([hidden]) .vocab-panel');
  await page.waitForFunction(() => !/reading/.test(document.querySelector('.vocab-wrap .lp-status').textContent));
  assert(true, 'the gear\'s «Vocabulary» opens the list');
  eq(await page.evaluate(() => [...document.querySelectorAll('.vocab-scope .lp-sc')].map(b => b.textContent + (b.getAttribute('aria-pressed') === 'true' ? '*' : ''))),
     ['Whole video*', 'Up to here'], 'it opens on Whole video, beside Up to here');
  eq(await rows(page), [
    {word: 'کتاب', n: '×2', mean: 'book'}, {word: 'دیدن', n: '×3', mean: 'to see · to meet'},
    {word: 'دوست', n: '×1', mean: 'friend'}, {word: 'خوب', n: '×1', mean: 'good'}, {word: 'باز', n: '×1', mean: 'again'}],
     'one row per word: کتاب and كتاب (an Arabic keyboard\'s) are one word, and a verb glossed two ways shows both meanings once');
  const verb = await page.evaluate(() => document.querySelectorAll('.vocab-wrap .vr-head')[1].textContent);
  assert(/pres\./.test(verb) && /بین/.test(verb) && /past/.test(verb), 'the verb is drawn with its stems, as the reader prints it: ' + verb);
  const d = await drawn(page);
  assert(d.right === d.w && d.rowHit, 'the panel is drawn at the right, its first row under its middle');
  const verbRow = page.locator('.vocab-wrap .vr-go').nth(1);
  const at = () => page.evaluate(() => [...document.querySelectorAll('.later-flash')].map(e => [+e.closest('.seg').dataset.i, +e.dataset.j]));
  for (const want of [[0, 1], [1, 1], [3, 1], [0, 1]]) {
    await verbRow.click();
    const got = await until(async () => { const a = await at(); return a.length && a[0][0] === want[0] && a; }, 'caption ' + want[0], {ms: 6000});
    eq(got[0], want, `دیدن: a click lights phrase ${want[1]} of caption ${want[0]}`);
    const t = await until(async () => { const x = await page.evaluate(() => ParsehPlayer.time()); return Math.abs(x - [0, 2, 6, 0][[0, 1, 3, 0].indexOf(want[0])]) < 0.6 ? x + 0.0001 : 0; }, 'the seek', {ms: 6000});
    assert(t > 0, 'and the video is at that caption\'s start');
  }
  await shot(page, 'c-video');
  // the cards, from the player's own sheet
  await tool(page, 'Make cards one after another').click();
  await page.waitForSelector('#anki:not([hidden]) .lq-strip');
  eq(await page.evaluate(() => ({fa: document.getElementById('afa').value, tr: document.getElementById('atr').value,
                                 en: document.getElementById('aen').value, strip: document.querySelector('#anki .lq-n').textContent})),
     {fa: 'کتاب', tr: 'ketāb', en: 'book', strip: 'item 1 of 5'}, 'the player\'s card sheet opens on the first word, with its own romanisation and meaning');
  await page.click('#anki .lq-stop');
  await page.waitForFunction(() => document.getElementById('anki').hidden);
  // up to here: the video at 2.5 s holds the first two captions
  await page.evaluate(() => { ParsehPlayer.pause(); ParsehPlayer.seek(2.5); });
  await until(async () => Math.abs(await page.evaluate(() => ParsehPlayer.time()) - 2.5) < 0.3, 'the video at 2.5 s', {ms: 6000});
  await tool(page, 'Up to here').click();
  await page.waitForFunction(() => document.querySelectorAll('.vocab-wrap .vr').length === 3);
  eq(await words(page), ['کتاب ×1', 'دیدن ×2', 'دوست ×1'], 'Up to here, at 2.5 s: the words of the first two captions');
  // a window wide enough for one line has the door beside «⚑ later», and the header is still one line
  await page.setViewportSize({width: 1920, height: 800});
  await sleep(200);
  const wide = await page.evaluate(() => {
    const b = document.querySelector('.vocab-btn'), r = b.getBoundingClientRect(), hd = document.querySelector('header');
    const h = Math.round(hd.getBoundingClientRect().height), next = b.nextSibling, parent = b.parentNode;
    parent.removeChild(b);
    const without = Math.round(hd.getBoundingClientRect().height);
    parent.insertBefore(b, next);
    return {beside: document.querySelector('.later-btn').nextElementSibling === b, shown: r.width > 0 && r.top >= 0, h, without};
  });
  assert(wide.beside && wide.shown && wide.h === wide.without,
         `at 1920px the door is drawn beside «⚑ later», and the header is no taller for it (${wide.h}px, ${wide.without}px)`);
  await page.close();

  const ar = await openVideo(ctx, MADE.ar_macro, 'ar-video');
  await ar.mouse.move(300, 500);
  await ar.keyboard.press('v');
  await ar.waitForSelector('.vocab-wrap:not([hidden]) .vocab-panel');
  await tool(ar, 'Whole video').click();
  await ar.waitForFunction(() => document.querySelectorAll('.vocab-wrap .vr').length === 3);
  eq(await rows(ar), [{word: 'خَرَجَ', n: '×1', mean: 'to go out'}, {word: 'ثَعْلَب', n: '×2', mean: 'fox, pl. ثَعَالِب · fox'},
                      {word: 'رَأَى', n: '×1', mean: 'to see'}],
     'Arabic: the fox written with and without its vowels is one word, its two meanings once each');
  const arv = await ar.evaluate(() => document.querySelector('.vocab-wrap .vr-head').textContent);
  assert(/impf\./.test(arv) && /masdar/.test(arv), 'an Arabic verb wears Arabic\'s own labels: ' + arv);
  await ar.close();

  // PLAIN-TEXT lines (a0.6.3 G6): cut by their shape, never guessed at
  const romOf = page => page.evaluate(() => [...document.querySelectorAll('.vocab-wrap .vr')].map(li =>
    [...li.querySelectorAll('.vr-head > .vr-rom')].map(e => e.textContent)[0] || ''));
  const statusOf = page => page.locator('.vocab-wrap .lp-status').textContent();
  async function openPlain(id, label) {
    const p = await openVideo(ctx, id, label);
    await p.evaluate(() => ParsehPlayer.vocab.panel().open());
    await p.waitForFunction(() => !/reading/.test((document.querySelector('.vocab-wrap .lp-status') || {}).textContent || 'reading'));
    await tool(p, 'Whole video').click();
    await p.waitForFunction(() => !/reading/.test(document.querySelector('.vocab-wrap .lp-status').textContent));
    return p;
  }
  const old = await openPlain(MADE.fa_video, 'plain-video');
  eq([await rows(old), await romOf(old)], [[{word: 'جا', n: '×1', mean: 'place'}], ['jā']],
     'the older plain Persian video lists its one word, with its romanisation');
  await old.close();

  const fap = await openPlain(MADE.fa_plain, 'fa-plain');
  eq(await rows(fap), [
    {word: 'کتاب', n: '×2', mean: 'book, + rā the object marker · volume'}, {word: 'خواندن', n: '×1', mean: 'to read'},
    {word: 'دست', n: '×1', mean: 'hand'}, {word: 'من', n: '×1', mean: 'I, me'}],
     'Persian plain text: one row per word, کتاب and كتاب one word, the verb\'s stems kept out of its meaning');
  eq(await romOf(fap), ['ketāb', 'xāndan', 'dast', 'man'], 'each with its romanisation, in italics after it');
  const fav = await fap.evaluate(() => document.querySelectorAll('.vocab-wrap .vr-head')[1].textContent);
  assert(/pres\./.test(fav) && /خوان/.test(fav) && /past/.test(fav) && /خواند/.test(fav), 'a plain verb is drawn with its stems, as a \\vb is: ' + fav);
  eq(await fap.evaluate(() => document.querySelector('.vocab-wrap .vr-head').getAttribute('dir')), 'rtl', 'right to left');
  eq(await statusOf(fap), '4 words, 5 entries in all; 1 line could not be read',
     'the line it cannot read is counted, the note is not');
  await fap.close();

  const itp = await openPlain(MADE.it_plain, 'it-plain');
  eq(await rows(itp), [
    {word: 'pane', n: '×1', mean: 'bread'}, {word: 'buono', n: '×1', mean: 'good, tasty'},
    {word: 'andare', n: '×1', mean: 'to go'}, {word: 'mercato', n: '×1', mean: 'market'}, {word: 'al', n: '×1', mean: '= a + il'}],
     'Italian plain text: the word the chunk\'s text holds, or the one before a separator, and a verb with its stems');
  const itv = await itp.evaluate(() => document.querySelectorAll('.vocab-wrap .vr-head')[2].textContent);
  assert(/pres\./.test(itv) && /vado/.test(itv) && /p\.p\./.test(itv), 'the Italian verb wears its stems: ' + itv);
  eq(await statusOf(itp), '5 words, 5 entries in all; 1 line could not be read',
     '«ciao hello» beside «Buongiorno» shows nowhere where the word ends, and is counted, not guessed');
  await itp.close();
  await ctx.close();
});

/* ====== d) a phone ====== */
await scene('d) a phone', async () => {
  const ctx = await ctxOf('phone'), page = await openReader(ctx, FA, 'phone');
  eq(await page.evaluate(() => document.querySelector('.vocab-btn').getClientRects().length), 0, 'the header has no door on a phone');
  // the gear's row is in its first theme, Levels & reading (a0.8.5), and no longer in Interface
  await page.locator('[data-parseh-gear]').first().tap();
  eq(await page.evaluate(() => { const g = ParsehGear.mounted(); g.open('interface');
       return [...document.querySelectorAll('button.pg-action')].filter(b => /^Vocabulary/.test(b.textContent.trim()) && b.getClientRects().length).length; }),
     0, 'Interface has no «Vocabulary» row');
  await page.evaluate(() => ParsehGear.mounted().open('levels'));
  const row = page.locator('button.pg-action', {hasText: 'Vocabulary'}).first();
  await row.waitFor({state: 'visible', timeout: 6000});
  assert(true, 'the row «Vocabulary» is in Levels & reading');
  await row.tap();
  await page.waitForSelector('.vocab-wrap.lp-sheet:not([hidden]) .vocab-panel');
  await page.waitForFunction(() => !/reading/.test(document.querySelector('.vocab-wrap .lp-status').textContent));
  const d = await drawn(page);
  assert(d.bottom === d.h && d.top > 0 && d.left >= 0 && d.right <= d.w && d.rowHit,
         `the gear's «Vocabulary» opens a sheet from the foot of the screen, its first row under its middle (${JSON.stringify(d)})`);
  eq(await page.evaluate(() => !!document.querySelector('.pg-sheet:not([hidden]), .pg-panel:not([hidden])') &&
                               getComputedStyle(document.querySelector('.pg-sheet, .pg-panel')).display !== 'none' &&
                               document.querySelector('.pg-sheet, .pg-panel').getClientRects().length > 0), false, 'the gear\'s sheet went down for it');
  eq(await small(page, '.vocab-wrap'), [], 'every control of the sheet is a finger\'s size, 48 px: the words, the tools, the ✕');
  await page.locator('.vocab-wrap .vocab-test').tap();
  eq(await small(page, '.vocab-wrap'), [], 'and «show the meaning», under Test myself');
  await page.locator('.vocab-wrap .vocab-test').tap();
  await page.evaluate(() => { document.querySelector('.vocab-wrap .lp-body').scrollTop = 0; });
  await shot(page, 'd-sheet');
  await page.locator('.vocab-wrap .vr-go').nth(3).tap();
  const l = await until(async () => { const x = await lit(page); return x.c.length && x; }, 'the place lit', {ms: 6000});
  eq([l.c, l.seen, await isOpen(page)], [[3], true, false], 'a tap on سال takes the sheet down and shows its place, lit');
  // the back gesture closes the sheet and leaves the page where it is
  await page.evaluate(() => ParsehVocabReader.panel.open());
  await page.waitForSelector('.vocab-wrap:not([hidden])');
  const url = page.url();
  await page.goBack();
  await until(async () => !(await isOpen(page)), 'the sheet closed by back', {ms: 4000});
  eq(page.url(), url, 'the back gesture closes the sheet and stays on the page');
  await page.setViewportSize({width: 320, height: 640});
  await page.evaluate(() => ParsehVocabReader.panel.open());
  await page.waitForSelector('.vocab-wrap:not([hidden])');
  // the list opens where it was left, at سال: its first row is a scroll away
  await page.evaluate(() => document.querySelector('.vocab-wrap .vr-go').scrollIntoView({block: 'nearest'}));
  const n = await drawn(page);
  assert(n.sideways <= 1 && n.right <= 320 && n.rowHit, `at 320px nothing in the sheet runs sideways, its first row in reach (${JSON.stringify(n)})`);
  await page.close();
  // A VIDEO ON A PHONE: the row in Watching & reading, the sheet, a tap on a word takes it down at the place
  const v = await openVideo(ctx, MADE.fa_macro, 'phone-video');
  await v.locator('[data-parseh-gear]').first().tap();
  await v.evaluate(() => ParsehGear.mounted().open('watching'));
  const vrow = v.locator('button.pg-action', {hasText: 'Vocabulary'}).first();
  await vrow.waitFor({state: 'visible', timeout: 6000});
  await vrow.tap();
  await v.waitForSelector('.vocab-wrap.lp-sheet:not([hidden]) .vocab-panel');
  await v.waitForFunction(() => document.querySelectorAll('.vocab-wrap .vr').length === 5);
  assert(true, 'a video on a phone: the row «Vocabulary» in Watching & reading opens the sheet, five words');
  await v.locator('.vocab-wrap .vr-go').nth(2).tap();
  const at = await until(async () => { const a = await v.evaluate(() => [...document.querySelectorAll('.later-flash')].map(e => +e.closest('.seg').dataset.i)); return a.length && a; }, 'the caption lit', {ms: 6000});
  eq([at[0], await isOpen(v)], [1, false], 'a tap on دوست takes the sheet down and lights caption 1');
  await ctx.close();
});

/* ====== f) a video with no vocabulary line, and a sound in place of a video ====== */
await scene('f) a video with no vocabulary line, and a sound', async () => {
  const NONE = /This video has no vocabulary lines yet/;
  for (const kind of ['desk', 'phone']) {
    const ctx = await ctxOf(kind), page = await openVideo(ctx, MADE.fa_bare, 'bare-' + kind);
    await page.evaluate(() => ParsehPlayer.vocab.panel().open());
    await page.waitForSelector('.vocab-wrap:not([hidden]) .vocab-panel');
    await until(() => page.evaluate(() => { const n = document.querySelector('.vocab-wrap .vocab-none'); return n && !n.hidden && n.textContent; }), 'the words', {ms: 6000});
    const said = await page.evaluate(() => {
      const vis = e => !!e && e.getClientRects().length > 0;
      const n = document.querySelector('.vocab-wrap .vocab-none');
      const r = n.getBoundingClientRect(), x = document.elementFromPoint(r.left + r.width / 2, r.top + Math.min(r.height / 2, 10));
      return {text: n.textContent, drawn: !!x && n.contains(x), rows: document.querySelectorAll('.vocab-wrap .vr').length,
              tools: ['.vocab-scope', '.vocab-order', '.vocab-find', '.lp-tools .lp-row'].filter(s => vis(document.querySelector('.vocab-wrap ' + s))),
              status: document.querySelector('.vocab-wrap .lp-status').textContent};
    });
    assert(NONE.test(said.text) && /gloss a stretch/.test(said.text) && /✎ edit/.test(said.text) && said.drawn,
           `${kind}: a video with no vocabulary line says so, and what gives it some: «${said.text}»`);
    eq([said.rows, said.tools, said.status], [0, [], ''], `${kind}: and no empty list, no tools with nothing to work on`);
    if (kind === 'phone') assert(/made on the computer/.test(said.text), 'on a phone it says the glosses are made on the computer');
    await shot(page, 'f-none-' + kind);
    await ctx.close();
  }
  // a video with lines, «Up to here» before the first: says that, not that the video has none
  const ctx = await ctxOf('desk'), page = await openVideo(ctx, MADE.fa_sound, 'sound');
  eq(await page.evaluate(() => ParsehPlayer.kind()), 'film', 'the sound is played as a film of one\'s own is');
  const b = await page.evaluate(() => { const e = document.querySelector('header .vocab-btn'), r = e.getBoundingClientRect(); const x = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!x && e.contains(x); });
  assert(b, 'a sound in place of a video has the door in its header at 1280px');
  await page.click('header .vocab-btn');
  await page.waitForFunction(() => document.querySelectorAll('.vocab-wrap .vr').length === 5);
  assert(true, 'and its list: five words');
  await ctx.close();
});

/* ====== g) an answer that comes after the list has drawn itself again ====== */
await scene('g) what Parseh chose, answered late', async () => {
  // the list itself (lib/vocab.js) on a page of words, with every answer in the test's hands: the sounds, which draw the
  // list again, and what Parseh chose, asked on a press.  Whichever comes first, the answer stands in the row, once
  const ctx = await ctxOf('desk'), page = await openReader(ctx, MADE.multi_fa, 'late');
  await page.evaluate(lang => {
    const held = () => { let go; const p = new Promise(r => { go = r; }); return {p, go}; };
    window.__t = {sounds: held(), asked: [], at: [], went: [], held};
    window.ParsehChoice = {block: cs => { const d = document.createElement('div'); d.className = 'vr-pchoice'; d.textContent = 'chose ' + cs[0].written; return d; }};
    __t.panel = ParsehVocab.panel({kind: 'book', lang, scopes: [{id: 'all', label: 'all'}, {id: 'far', label: 'far'}], scope: () => 'all',
      chunks: scope => [{at: {s: scope === 'far' ? 7 : 0, j: 0}, voc: '\\dw{سلام}{} hello; \\dw{کتاب}{} book; \\dw{آب}{} water', text: 'سلام کتاب آب', tr: ''}],
      goTo: at => { __t.went.push(at.s); }, sounds: () => __t.sounds.p,
      choose: at => { const h = held(); __t.asked.push(h); __t.at.push(at.s); return h.p; }});
    __t.panel.open();
  }, LANGS.fa);
  await page.waitForFunction(() => document.querySelectorAll('.vocab-wrap .vr').length === 3);
  eq(await page.evaluate(() => __t.panel.words().map(w => w.rom || '')), ['', '', ''], 'three words whose line gives no sound, so their sounds are asked');
  const row = n => page.evaluate(n => { const li = document.querySelectorAll('.vocab-wrap .vr')[n], b = li.querySelector('.vr-pch');
    return {button: b ? (b.disabled ? 'asked' : 'ready') : 'none', said: [...li.querySelectorAll('.vr-pchnone, .vr-pchoice')].map(e => e.textContent)}; }, n);
  const press = n => page.locator('.vocab-wrap .vr').nth(n).locator('.vr-pch').click();
  const answer = (k, a, why) => page.evaluate(async ([k, a, why]) => { __t.asked[k].go(why ? Object.assign([], {why}) : a); await new Promise(r => setTimeout(r, 0)); }, [k, a, why]);
  // before anything: drawn once already (the list is drawn twice at its opening), so the row is one that was kept
  await press(0);
  eq(await row(0), {button: 'asked', said: []}, 'pressed: the button says its sentence is being read');
  await answer(0, null, 'No computer is paired with this device.');
  eq(await row(0), {button: 'ready', said: ['No computer is paired with this device.']}, 'nobody to ask: why, in the row, and the button is there to press again');
  await press(0);
  await answer(1, null, 'Desk does not answer.');
  eq(await row(0), {button: 'ready', said: ['Desk does not answer.']}, 'asked again: one line, the last answer');
  // asked, then the sounds come and draw the list again, then the answer
  await press(1); await press(2);
  const word = await page.evaluate(() => { const w = __t.panel.words(); __t.sounds.go(Object.fromEntries(w.map(x => [x.word, {sound: 'sedā', source: 'the dictionary'}]))); return [w[1].word, w[2].word]; });
  await page.waitForFunction(() => document.querySelectorAll('.vocab-wrap .vr-looked').length === 3);
  eq([await row(1), await row(2)], [{button: 'asked', said: []}, {button: 'asked', said: []}], 'the list drawn again while it is asked: still said to be asked, and not to be pressed twice');
  await answer(2, [{written: word[0]}]);
  await answer(3, [{written: 'دیگر'}]);
  eq([await row(1), await row(2)], [{button: 'none', said: ['chose ' + word[0]]}, {button: 'none', said: ['Parseh has nothing of its own to say about this word there.']}], 'an answer that comes after the list was drawn again stands in its row');
  // and stays through the draws that follow
  await page.locator('.vocab-wrap .vocab-order .lp-sc').nth(1).click();
  await page.locator('.vocab-wrap .vocab-order .lp-sc').nth(0).click();
  eq([(await row(0)).said.length, (await row(1)).said.length, (await row(2)).said.length], [1, 1, 1], 'put in another order and back: every answer is still there, once');
  // other words of the same names (another scope: the word first comes elsewhere), in rows that say the same: the very
  // buttons are kept, and each acts on the word its row holds NOW
  await page.evaluate(() => { for (const b of document.querySelectorAll('.vocab-wrap .vr button')) b.__was = true; });
  await page.locator('.vocab-wrap .vocab-scope .lp-sc').nth(1).click();
  await page.waitForFunction(() => __t.panel.words().every(w => w.at[0].s === 7));
  const kept = await page.evaluate(() => { const li = document.querySelector('.vocab-wrap .vr'); return [li.querySelector('.vr-go').__was === true, li.querySelector('.vr-pch').__was === true]; });
  await press(0);
  await page.locator('.vocab-wrap .vr-go').nth(1).click();
  await until(() => page.evaluate(() => __t.went.length), 'gone there', {ms: 4000});
  eq([kept, await page.evaluate(() => [__t.at.pop(), __t.went.pop()])], [[true, true], [7, 7]], 'a button kept from before acts on the word as it is now, not as it was made');
  // the only other things in a row: marks with nothing to press (the sound's, the written entries'), and the block of
  // what was chosen, which is one element, moved
  eq(await page.evaluate(() => [...new Set([...document.querySelectorAll('.vocab-wrap .vr button')].map(b => b.className.split(' ')[0]))].sort()), ['vr-go', 'vr-pch'], 'no other button stands in a row');
  await ctx.close();
});
} catch (e) { failure = e; }

/* ====== e) nothing went wrong ====== */
console.log('e) nothing went wrong');
if (browser) await browser.close();
try { await hub.stop(); } catch (e) { failed('e) ' + String(e.message || e)); }
try {
  eq(errors, [], 'no page threw or logged an error');
  const said = hub.log();
  assert(!/Traceback|Exception/.test(said), 'the server did not print a traceback' + (/Traceback/.test(said) ? ': ' + said.slice(said.indexOf('Traceback'), said.indexOf('Traceback') + 400) : ''));
  eq((await run(PY, ['-c', OWN])).out, configBefore, 'the checkout\'s config/ is as it was');
} catch (e) { failed('e) ' + String(e.message || e).split('\n').slice(0, 3).join(' | ')); }
if (failure) failed(String(failure.stack || failure));
done();
