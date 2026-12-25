// SPDX-License-Identifier: GPL-3.0-or-later
/* THE SHELVES: THE PILLS, AND FINDING THINGS (a0.7.3, P1; lib/shelffind.js, lib/shelffind.css, lib/shelffind.py;
   docs/app-ui.md "Finding things on a shelf").  Against the REAL hub over a temporary tree (tests/shelffind_harness.py:
   sixty videos in eight channels in English, Persian, Japanese and Arabic; four books; two studio documents), measured
   where the page is drawn:

     CHROME_BIN=… PARSEH_PYTHON=… flock ~/.cache/parseh-suite.lock deno run --allow-all tests/shelffind.mjs

   pills  -- the hub's count pills, once the counts have come: each as tall as its text (one line plus its padding),
             the reserve of the row gone; and with a count still awaited (its slot unfilled), the row is as tall as it will be (a0.8.0: no reserve)
             and the pills are still as tall as their text.  The computer's hub (1280 px), the mobile layout (390 px),
             and the app's (phone).
   fold   -- lib/shelffind.js's fold agrees with lib/languages.py's find_fold, string for string.
   videos -- /youtube/ on the computer: the bar; the channels shut, in the order of their newest video; a search for
             "cafe creme", for Persian typed against Arabic letters, without its ZWNJ, for 猫, for a word of a blurb,
             for a language by its two names; nothing found says so and clears; with a chip picked, what the chip hides
             is said and "Show every language" shows it; the order by title, remembered; a channel opened by its
             button (the link not followed), remembered; the channel list jumps to a channel and opens it; a video
             followed comes first in "Recently opened"; "/" and Escape; no sideways scroll at 1280 and at 390 px.
   chan   -- a channel's page (computer and device): its channel list goes to another channel's page.
   books  -- /books/ and /m/books/: by a translated title, a Turkish word typed without its letters, a language; a
             reader opened is written down as opened.
   device -- /m/videos/ in the mobile mode at 390 px: two rows, 44-px targets, Persian typed runs right to left,
             the jump, the fold; no sideways scroll.
   studio -- the library's "Recently opened" (a document's page opened comes first) and its search folded.
   app    -- the app's /m/videos/ (phone, upright and sideways): the videos open under their channels, 48-px targets,
             a fold, a search, a jump; /m/books/ finds. */
import { chromium } from 'npm:playwright-core@1.52.0';
import { startDevice, settle } from './lib/applaunch.mjs';
import { check, done, sleep, until } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const td = new TextDecoder();
const errors = [];

// the tree is built by the harness (its last line: what it made), kept past the hub's stop for the app's copy of it
let MADE = null;
const hub = await startServer({harness: 'tests/shelffind_harness.py', args: ['serve', '{tree}', '{port}'], ready: '/__ready', keep: true,
  build: async tree => {
    const built = await new Deno.Command(PY, {args: ['tests/shelffind_harness.py', 'build', tree], stdout: 'piped', stderr: 'piped'}).output();
    if (!built.success) throw Error(td.decode(built.stderr) || td.decode(built.stdout));
    MADE = JSON.parse(td.decode(built.stdout).trim().split('\n').pop());
  }});
const TREE = hub.tree;
const B = hub.base;
await until(async () => { const r = await fetch(B + '/__ready'); await r.body?.cancel(); return r.ok; }, 'the hub ready', {ms: 60000, every: 250,
  show: async () => hub.log().slice(-3000)});
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const DESK = {viewport: {width: 1280, height: 800}};
const PHONE = {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true};
async function newPage(opts, mode = 'browser') {
  const ctx = await browser.newContext(opts);
  await ctx.addCookies([{name: 'parseh_mode', value: mode, url: B}]);
  await ctx.addInitScript(m => { try { if (!localStorage.getItem('parseh_mode')) localStorage.setItem('parseh_mode', m); } catch (_) {} }, mode);
  const page = await ctx.newPage();
  page.on('pageerror', e => { errors.push(e.message); console.log('  PAGE ERROR ' + e.message); });
  return page;
}

/* what is on the screen */
const shown = (page, sel) => page.evaluate(s => [...document.querySelectorAll(s)].filter(e => e.getClientRects().length).map(e =>
  e.getAttribute('data-find-head') || e.getAttribute('href') || e.getAttribute('data-find-title') || e.textContent.trim().slice(0, 40)), sel);
const items = page => shown(page, '[data-find-item]');
const heads = page => shown(page, '[data-find-head]');
const said = page => page.evaluate(() => (document.querySelector('.sf-say') || {}).textContent || '');
async function type(page, text) {
  await page.fill('.sf-q', text);
  // the search is drawn at the next frame (lib/shelffind.js): a page still busy just after it loaded drew it 700 ms
  // later, after a fixed wait had read the list (seen on main and on a0.8.3's branch alike); two frames are after it
  await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.waitForTimeout(120);
}
const vid = (chan, i) => MADE.videos.filter(v => v.channel === chan)[i].id;
const sideways = page => page.evaluate(() => document.scrollingElement.scrollWidth > innerWidth + 1);
// the heads of one language, in the page's order: data-find-head is "<lang>:<slug>"
const headsOf = async (page, lang) => (await heads(page)).filter(h => h.startsWith(lang + ':')).map(h => h.split(':')[1]);

/* ---------------- the pills ---------------- */
async function pills(page, scope) {
  return await page.evaluate(scope => {
    const out = [];
    for (const t of document.querySelectorAll(scope + ' .tag')) {
      if (!t.getClientRects().length || getComputedStyle(t).visibility === 'hidden' || !t.textContent.trim()) continue;
      const r = t.getBoundingClientRect(), cs = getComputedStyle(t);
      const range = document.createRange();
      range.selectNodeContents(t);
      // one line of its text: its line-height, or the text's own box where that is `normal`
      const line = cs.lineHeight === 'normal' ? Math.max(0, ...[...range.getClientRects()].map(x => x.height)) : parseFloat(cs.lineHeight);
      const pad = ['paddingTop', 'paddingBottom', 'borderTopWidth', 'borderBottomWidth'].reduce((a, k) => a + parseFloat(cs[k]), 0);
      out.push({text: t.textContent.trim(), h: Math.round(r.height * 10) / 10, most: Math.ceil(line + pad + 1)});
    }
    const rows = [...document.querySelectorAll(scope + ' .tags, ' + scope + ' .m-tags')].filter(x => x.getClientRects().length && x.querySelector('template[data-hub-count]'))
      .map(x => ({minH: getComputedStyle(x).minHeight, waiting: !!x.querySelector('template[data-hub-count]:not([data-filled])')}));
    return {out, rows};
  }, scope);
}
async function pillsCheck(page, scope, where) {
  await page.waitForFunction(() => document.querySelector('template[data-hub-count="nxdue"][data-filled]'), null, {timeout: 20000});
  await page.waitForTimeout(300);
  const p = await pills(page, scope);
  const tall = p.out.filter(x => x.h > x.most);
  check(p.out.length >= 6 && !tall.length, where + ': every count pill as tall as its text (' + p.out.length + ' measured)', tall.length ? tall : p.out);
  check(p.rows.length && p.rows.every(r => r.minH !== '51px'), where + ': no row keeps the reserve once its counts are in', p.rows);
  // a count still awaited: its row keeps the reserve, and its pills are still no taller than their text
  await page.evaluate(() => document.querySelectorAll('template[data-hub-count="nxdue"],template[data-hub-count="nchan"]').forEach(t => t.removeAttribute('data-filled')));
  await page.waitForTimeout(100);
  const q = await pills(page, scope);
  const tall2 = q.out.filter(x => x.h > x.most);
  check(!tall2.length, where + ': a count still awaited -- the pills are still as tall as their text', tall2);
  return q;
}
console.log('\n== pills');
{
  const page = await newPage(DESK);
  await page.goto(B + '/');
  const q = await pillsCheck(page, '.hub-browser .doors', 'the computer\'s hub');
  // a0.8.0: three doors to a row leave room for two pills on one line, so the 51-px reserve is gone and a row
  // awaiting its counts must be exactly as tall as the row that has them (nothing moves when they arrive)
  const tall = () => page.evaluate(() => [...document.querySelectorAll('.hub-browser .doors > a.door')].map(d => Math.round(d.getBoundingClientRect().height)));
  const waiting = await tall();
  await page.evaluate(() => document.querySelectorAll('template[data-hub-count]').forEach(t => t.setAttribute('data-filled', '')));
  const filled = await tall();
  check(q.rows.every(r => r.minH !== '51px') && JSON.stringify(waiting) === JSON.stringify(filled), 'the computer\'s hub: a row still waiting is as tall as when its counts are in, with no reserve', {waiting, filled, rows: q.rows});
  await page.context().close();
  const m = await newPage(PHONE, 'mobile');
  await m.goto(B + '/');
  await pillsCheck(m, '.m-door', 'the mobile hub (390 px)');
  await m.context().close();
}

/* ---------------- the fold, in both languages ---------------- */
console.log('\n== the fold: JavaScript and Python agree');
{
  const samples = ['Café crème', 'CAFÉ', 'Yağmurlu bir kış', 'İYİ', 'ёлка', 'كتاب علي', 'کتاب علی', 'می‌خواهم بروم',
                   'مدرسة', 'ﻛﺘﺎﺏ', 'إسلام', 'كَتَبَ', '۱۲۳', '٤٥', 'ΟΔΟΣ', 'がか', 'ﾊﾟﾘ', 'ＡＢＣ', 'शहऱ', '  two   spaces ',
                   'نامه‌ٔ', 'ـــکتاب', '‏mark'];
  // own child: a one-shot python reading the samples on stdin (lib/languages.py find_fold), not a server
  const cmd = new Deno.Command(PY, {args: ['-c', 'import sys,json; sys.path.insert(0,"lib"); import languages; ' +
    'print(json.dumps([languages.find_fold(s) for s in json.load(sys.stdin)]))'], stdin: 'piped', stdout: 'piped', stderr: 'piped'}).spawn();
  const w = cmd.stdin.getWriter(); await w.write(new TextEncoder().encode(JSON.stringify(samples))); await w.close();
  const out = await cmd.output();
  const py = JSON.parse(td.decode(out.stdout));
  const page = await newPage(DESK);
  await page.goto(B + '/youtube/');
  await page.waitForFunction(() => window.ParsehFind);
  const js = await page.evaluate(s => s.map(x => ParsehFind.fold(x)), samples);
  const differ = samples.map((s, i) => [s, py[i], js[i]]).filter(x => x[1] !== x[2]);
  check(!differ.length, 'lib/shelffind.js folds as lib/languages.py find_fold (' + samples.length + ' strings)', differ);
  await page.context().close();
}

/* ---------------- the videos on the computer ---------------- */
console.log('\n== /youtube/ on the computer');
{
  const page = await newPage(DESK);
  await page.goto(B + '/youtube/');
  await page.waitForSelector('.sf-q');
  const bar = await page.evaluate(() => ({
    sorts: [...document.querySelectorAll('.sf-sort option')].map(o => o.value + ':' + o.textContent),
    chans: [...document.querySelectorAll('.sf-chan option')].map(o => o.textContent),
    q: document.querySelector('.sf-q').getAttribute('aria-label'), sort: document.querySelector('.sf-sort').value}));
  check(bar.sorts.join() === 'added:Recently added,opened:Recently opened,title:Title' && bar.sort === 'added' &&
        bar.chans.length === 9 && bar.chans.includes('Easy English (10)') && bar.chans.includes('دختر ایران (9)') && /Find a video/.test(bar.q),
        'the bar: a search, the order (recently added first), the channels with their counts', bar);
  check((await heads(page)).length === 8 && (await items(page)).length === 0, 'the channels shut: eight channel cards, no video',
        [await heads(page), await items(page)]);
  check((await headsOf(page, 'en')).join() === 'kitchen-stories,street-talk,easy-english', 'the channels in the order of their newest video',
        await headsOf(page, 'en'));
  check((await headsOf(page, 'fa')).length === 3 &&
        (await headsOf(page, 'fa'))[1] === 'persian-pod', 'the Persian ones too: Persian Pod between the newer and the older', await headsOf(page, 'fa'));
  check(await page.evaluate(() => document.querySelector('.sf-row').getBoundingClientRect().height < 50), 'the bar in one row at 1280 px');

  const finds = [['cafe creme', [vid('Kitchen Stories', 1)]], ['کتاب علی', [vid('Persian Pod', 2)]],
                 ['میخواهم', [vid('Persian Pod', 3)]], ['猫', [vid('Nihongo Now', 4)]], ['lighthouse', [vid('Street Talk', 5)]],
                 ['  STREET   night ', [vid('Street Talk', 5)]]];
  for (const [q, want] of finds) {
    await type(page, q);
    const got = (await items(page)).map(h => h.split('/').filter(Boolean).pop());
    check(got.join() === want.join(), 'a search for "' + q + '" finds ' + want.join(), got);
  }
  await type(page, 'cafe creme');
  check((await heads(page)).join() === 'en:kitchen-stories' && (await shown(page, '.lang-head')).length === 1 && /^1 video found/.test(await said(page)),
        'what it found is under its channel, the other channels and languages gone',
        [await heads(page), await said(page)]);
  await type(page, 'persian');
  check((await items(page)).length === 22, 'a language by its name finds its 22 videos', (await items(page)).length);
  await type(page, 'فارسی');
  check((await items(page)).length === 22, 'and by its own name', (await items(page)).length);
  await type(page, 'zzqx');
  check((await items(page)).length === 0 && /Nothing on this shelf matches “zzqx”/.test(await said(page)), 'nothing found says so', await said(page));
  await page.click('.sf-say .sf-btn');
  check((await heads(page)).length === 8 && (await items(page)).length === 0 &&
        await page.evaluate(() => document.activeElement && document.activeElement.classList.contains('sf-q')), 'Clear the search: the channels back, shut');

  // a chip picked, and the search: both decide
  await page.click('.parseh-langs .chip[data-pick="fa"]');
  await page.waitForTimeout(150);
  await type(page, 'easy');
  const s1 = await said(page);
  check((await items(page)).length === 0 &&
        /Nothing in the language picked matches “easy”; 10 videos in other languages do/.test(s1), 'Persian picked, "easy": nothing in it, and the ten elsewhere said', s1);
  await page.click('.sf-say .sf-btn >> text=Show every language');
  await page.waitForTimeout(200);
  check((await items(page)).length === 10, 'Show every language: the ten Easy English videos', (await items(page)).length);
  await page.click('.parseh-langs .chip[data-pick="ja"]');
  await page.waitForTimeout(150);
  await type(page, 'lesson');
  check((await items(page)).length === 6 && /^6 videos found/.test(await said(page)), 'Japanese picked, "lesson": the chip and the search together (6: the seventh is Cat time)', [await items(page), await said(page)]);
  await page.click('.parseh-langs .chip[data-pick="all"]');
  await type(page, '');

  // the order by title, remembered
  await page.selectOption('.sf-sort', 'title');
  check((await headsOf(page, 'en')).join() === 'easy-english,kitchen-stories,street-talk', 'by title: the channels alphabetical', await headsOf(page, 'en'));
  await page.reload();
  await page.waitForSelector('.sf-q');
  check(await page.inputValue('.sf-sort') === 'title' &&
        (await headsOf(page, 'en')).join() === 'easy-english,kitchen-stories,street-talk', 'the order remembered on this device');
  await page.selectOption('.sf-sort', 'added');

  // a channel opened by its button, not followed; remembered
  const before = page.url();
  await page.click('[data-find-head="en:street-talk"] .sf-fold');
  await page.waitForTimeout(150);
  const open = await items(page);
  check(page.url() === before && open.length === 8, 'the fold button opens the channel where it is (the link not followed)', [page.url(), open.length]);
  check(open[0].includes(vid('Street Talk', 7)), 'its videos newest first', open);
  check(await page.evaluate(() => { const b = document.querySelector('[data-find-head="en:street-talk"] .sf-fold');
    return b.getAttribute('aria-expanded') === 'true' && /8 videos/.test(b.textContent); }), 'the button says so');
  await page.reload();
  await page.waitForSelector('.sf-q');
  check((await items(page)).length === 8, 'opened, remembered on this device');
  await page.click('[data-find-head="en:street-talk"] .sf-fold');
  await page.waitForTimeout(100);
  check((await items(page)).length === 0, 'shut again');

  // the jump
  await page.selectOption('.sf-chan', 'nihongo-now');
  await page.waitForTimeout(300);
  const jumped = await page.evaluate(() => { const h = document.querySelector('[data-find-head="ja:nihongo-now"]').getBoundingClientRect(); return {top: h.top, vh: innerHeight}; });
  check(jumped.top >= 0 && jumped.top < 200 &&
        (await items(page)).length === 7 && await page.inputValue('.sf-chan') === '', 'the channel list jumps to Nihongo Now, at the top of the screen, open', jumped);
  await page.click('[data-find-head="ja:nihongo-now"] .sf-fold');

  // recently opened: a video followed
  await page.click('[data-find-head="en:easy-english"] .sf-fold');
  const target = vid('Easy English', 2);
  await page.click('a[href="/youtube/v/' + target + '/"] .lat');
  await page.waitForURL(/\/youtube\/v\//);
  const kept = await page.evaluate(() => JSON.parse(localStorage.getItem('parseh_opened') || '{}'));
  check(('/youtube/v/' + target + '/') in kept, 'the player opened is written down as opened', kept);
  await page.goBack();
  await page.waitForSelector('.sf-q');
  await page.selectOption('.sf-sort', 'opened');
  await page.waitForTimeout(100);
  const firstEn = (await headsOf(page, 'en'))[0], firstItem = (await items(page))[0];
  check(firstEn === 'easy-english' && firstItem.includes(target), 'Recently opened: its channel first, and it first in its channel', [firstEn, firstItem]);
  await page.selectOption('.sf-sort', 'added');
  await page.click('[data-find-head="en:easy-english"] .sf-fold');

  // the keyboard
  await page.click('h1');
  await page.keyboard.press('/');
  check(await page.evaluate(() => document.activeElement.classList.contains('sf-q')), '"/" puts the cursor in the search');
  await page.keyboard.type('cafe');
  await page.waitForTimeout(100);
  await page.keyboard.press('Escape');
  check(await page.inputValue('.sf-q') === '' && (await items(page)).length === 0, 'Escape clears it');
  check(!(await sideways(page)), 'no sideways scroll at 1280 px');
  await page.setViewportSize({width: 390, height: 844});
  await page.waitForTimeout(150);
  check(!(await sideways(page)) &&
        await page.evaluate(() => { const q = document.querySelector('.sf-q').getBoundingClientRect(), s = document.querySelector('.sf-sort').getBoundingClientRect(); return s.top >= q.bottom - 1; }), 'at 390 px: the field on its own row, the order and channels under it, no sideways scroll');
  await page.context().close();
}

/* ---------------- a channel's page ---------------- */
console.log('\n== a channel\'s page');
for (const [path, mode, opts] of [['/youtube/c/persian-pod/', 'browser', DESK], ['/m/videos/persian-pod/', 'mobile', PHONE]]) {
  const page = await newPage(opts, mode);
  await page.goto(B + path);
  await page.waitForSelector('.sf-q');
  check((await items(page)).length === 7 && (await items(page))[0].includes(vid('Persian Pod', 6)), path + ': its seven videos, newest first', await items(page));
  check(await page.evaluate(() => [...document.querySelectorAll('.sf-chan option')].some(o => o.disabled && /Persian Pod/.test(o.textContent))), path + ': itself in the list, not to be picked');
  await type(page, 'علي');
  check((await items(page)).length === 1, path + ': a search there');
  await Promise.all([page.waitForURL(/easy-english/), page.selectOption('.sf-chan', 'easy-english')]);
  check(/\/easy-english\/$/.test(page.url()), path + ': another channel picked goes to its page', page.url());
  await page.context().close();
}

/* ---------------- the books ---------------- */
console.log('\n== the books');
for (const [path, mode, opts] of [['/books/', 'browser', DESK], ['/m/books/', 'mobile', PHONE]]) {
  const page = await newPage(opts, mode);
  await page.goto(B + path);
  await page.waitForSelector('.sf-q');
  check((await items(page)).length === 4, path + ': four books, a bar');
  for (const [q, n, what] of [['sugar', 1, 'a translated title'], ['yagmurlu kis', 1, 'Turkish typed without its letters'],
                              ['japanese', 1, 'a language'], ['momotaro', 1, 'a Latin title'], ['nothing like this', 0, 'nothing']]) {
    await type(page, q);
    check((await items(page)).length === n, path + ': "' + q + '" (' + what + ')', (await items(page)).length);
  }
  check(!(await sideways(page)), path + ': no sideways scroll');
  await page.context().close();
}
{
  const page = await newPage(DESK);
  await page.goto(B + '/books/persian/mini-fa/reader/');
  await page.waitForLoadState('load');
  const kept = await page.evaluate(() => JSON.parse(localStorage.getItem('parseh_opened') || '{}'));
  check('/books/persian/mini-fa/reader/' in kept, 'a reader opened is written down as opened', kept);
  await page.context().close();
}

/* ---------------- the device's videos, mobile mode ---------------- */
console.log('\n== /m/videos/ at 390 px');
{
  const page = await newPage(PHONE, 'mobile');
  await page.goto(B + '/m/videos/');
  await page.waitForSelector('.sf-q');
  const t = await page.evaluate(() => ['.sf-q', '.sf-sort', '.sf-chan'].map(s => Math.round(document.querySelector(s).getBoundingClientRect().height)));
  check(t.every(h => h >= 44), 'the field, the order, the channels: a finger\'s targets', t);
  check((await heads(page)).length === 8 && (await items(page)).length === 0, 'the channels shut, eight cards');
  await type(page, 'کتاب علی');
  check(await page.evaluate(() => document.querySelector('.sf-q').matches(':dir(rtl)')), 'Persian typed runs right to left in the field');
  check((await items(page)).length === 1, 'and finds the video written in Arabic letters');
  await type(page, '');
  await page.selectOption('.sf-chan', 'arabic-with-laila');
  await page.waitForTimeout(300);
  check((await items(page)).length === 6, 'the jump opens Arabic with Laila');
  const fb = await page.evaluate(() => Math.round(document.querySelector('[data-find-head="ar:arabic-with-laila"] .sf-fold').getBoundingClientRect().height));
  check(fb >= 44, 'its fold button a finger\'s target', fb);
  await page.tap('[data-find-head="ar:arabic-with-laila"] .sf-fold');
  await page.waitForTimeout(150);
  check((await items(page)).length === 0 && /\/m\/videos\/$/.test(page.url()), 'tapped, it shuts, the card not followed', page.url());
  check(!(await sideways(page)), 'no sideways scroll');
  await page.context().close();
}

/* ---------------- the studio ---------------- */
console.log('\n== the studio library');
{
  const page = await newPage(DESK);
  const fa = MADE.docs[1].id;
  await page.goto(B + '/studio/');
  await page.waitForSelector('#sort');
  check(await page.evaluate(() =>
    [...document.querySelectorAll('#sort option')].map(o => o.value + ':' + o.textContent).join() ===
    'updated:Last modified,created:Recently added,opened:Recently opened,title:Title A–Z'), 'the order offers Recently added and Recently opened');
  await page.waitForSelector('a.card[data-id="' + fa + '"]', {timeout: 20000});
  const href = await page.evaluate(id => document.querySelector('a.card[data-id="' + id + '"]').getAttribute('href'), fa);
  await page.goto(B + href);
  await page.waitForLoadState('load');
  await page.goto(B + '/studio/');
  await page.waitForSelector('a.card');
  await page.selectOption('#sort', 'opened');
  await until(async () => await page.evaluate(() => document.querySelector('a.card').dataset.id) === fa, 'the library drawn again, recently opened first');
  check(await page.evaluate(() => document.querySelector('a.card').dataset.id) === fa, 'Recently opened: the document opened comes first');
  await page.fill('#search', 'cafe');
  await until(async () => await page.evaluate(() => [...document.querySelectorAll('a.card')].filter(c => c.getClientRects().length).length === 1),
              'the library drawn again for "cafe"');
  const cards = await page.evaluate(() => [...document.querySelectorAll('a.card')].filter(c => c.getClientRects().length).map(c => c.querySelector('h3').textContent));
  check(cards.join() === 'Café au lait', 'a search for "cafe" finds "Café au lait"', cards);
  await page.fill('#search', 'کتاب');
  await until(async () => await page.evaluate(id => [...document.querySelectorAll('a.card')].filter(c => c.getClientRects().length).map(c => c.dataset.id).join() === id, fa),
              'the library drawn again for "کتاب"');
  const cards2 = await page.evaluate(() => [...document.querySelectorAll('a.card')].filter(c => c.getClientRects().length).map(c => c.dataset.id));
  check(cards2.join() === fa, 'Persian letters typed find the title written in Arabic ones', cards2);
  await page.fill('#search', '');
  await page.selectOption('#sort', 'updated');
  await page.context().close();
}
await hub.stop();

/* ---------------- the app ---------------- */
console.log('\n== the app');
let dev = null;
try {
  dev = await startDevice({form: 'phone', tree: 'copy:' + TREE, partner: false, limits: true, headless: true});
  const p = dev.page;
  p.on('pageerror', e => { errors.push(e.message); console.log('  PAGE ERROR ' + e.message); });
  await dev.open('/');
  await pillsCheck(p, '.m-door', 'the app\'s hub (phone)');
  await dev.open('/m/videos/');
  await p.waitForSelector('.sf-q');
  await until(async () => (await items(p)).length === 60, 'the app\'s videos drawn under their channels');
  check((await items(p)).length === 60 && (await heads(p)).length === 8, 'the videos under their channels, open: sixty', (await items(p)).length);
  const t = await p.evaluate(() => ['.sf-q', '.sf-sort', '.sf-chan', '.sf-fold'].map(s => Math.round(document.querySelector(s).getBoundingClientRect().height)));
  check(t.every(h => h >= 48), 'the field, the order, the channels, a fold: 48 px', t);
  await p.tap('[data-find-head="en:easy-english"] .sf-fold');
  await sleep(200);
  check((await items(p)).length === 50, 'Easy English shut: fifty left', (await items(p)).length);
  await type(p, 'cafe');
  check((await items(p)).length === 1, 'a search looks through it: Café crème');
  await type(p, 'easy 3');
  check((await items(p)).length === 1, 'and through the shut channel', await items(p));
  await type(p, '');
  await p.selectOption('.sf-chan', 'easy-english');
  await sleep(300);
  check((await items(p)).length === 60, 'the jump to Easy English opens it again');
  check(!(await sideways(p)), 'no sideways scroll, upright');
  await dev.turn('phone-sideways');
  await sleep(300);
  check(!(await sideways(p)) &&
        await p.evaluate(() => document.querySelector('.sf-row').getBoundingClientRect().right <= innerWidth), 'sideways: the bar in the column, no sideways scroll');
  await dev.turn('phone');
  await dev.open('/m/books/');
  await p.waitForSelector('.sf-q');
  await type(p, 'sugar');
  check((await items(p)).length === 1, 'the app\'s books: found by a translated title');
} catch (e) {
  check(false, 'the app part ran', e && e.stack || String(e));
} finally {
  if (dev) await dev.close();
}

await browser.close();
check(!errors.length, 'no page error', errors);
await Deno.remove(TREE, {recursive: true}).catch(() => {});
done();
