// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { startDevice, settle } from './lib/applaunch.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/later_exchange.mjs
//      LATER_SHOTS=<dir> saves the screenshots; --forms phone,tablet narrows part b)
//
// REVIEW LATER RECEIVES ENTRIES FROM OTHER APPS (a0.7.1, docs/later-exchange.md) -- DRIVEN.
//
//  a) ON THE REAL HUB (tests/cardkit_harness.py), a computer's window: a file sent to
//     POST /__later/receive lands as flags of the kind `outside`; /later/ draws them grouped
//     per sender (its name, «from another app», its link), each row with its text in its own
//     language and direction, the group where a book's chapter is, no ▶, «Open in Example
//     Reader» only for an https link (a custom scheme is the app's, javascript: never), the
//     sentence's translation under the sentence -- for a book's flag too; Copy the list's
//     table has the two new columns; Test myself, ✕ and Undo; Import… with two files (one
//     refused, in its words), and a file dropped on the list.  Import… is there on an empty list.
//  b) THE PHONE'S LAYOUT of the same page, by touch: the group, the rows, Import….
//  c) A READER'S SIDEBAR showing everything: the sender's group, no ▶, never located.
//  d) THROUGH THE LAUNCHER (tests/lib/applaunch.mjs), the app mode on a device, in the four forms by
//     touch: Share into Parseh (the inbox and the poke, the toast's words), a refused share said
//     on Review later with Dismiss, a custom-scheme link drawn, javascript: never, Import… through
//     ParsehBridge.pickFile, a share while the server is stopped taken at its next start.
//  e) NOTHING WENT WRONG: no page error but the ones provoked, no server traceback, config/ untouched.
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('LATER_SHOTS') || '';
const argi = Deno.args.indexOf('--forms');
const FORMS4 = (argi >= 0 ? Deno.args[argi + 1] : 'phone,phone-sideways,tablet,tablet-sideways').split(',');
const TMP = await Deno.makeTempDir({prefix: 'parseh-later-x-'});
const td = new TextDecoder();
let passed = 0;
const failures = [];
const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); passed++; console.log('  ok', m); };
const eq = (a, b, m) => {
  if (JSON.stringify(a) !== JSON.stringify(b)) throw Error(`FAIL: ${m}\n     got  ${JSON.stringify(a)}\n     want ${JSON.stringify(b)}`);
  passed++;
  console.log('  ok', m);
};
const sleep = ms => new Promise(r => setTimeout(r, ms));
const FIX = root + '/tests/fixtures/later-exchange/';
const SAMPLE = await Deno.readFile(FIX + 'sample.parseh-later.json');
const MIME = 'application/vnd.parseh.later+json';
const FIXTURE = await Deno.readTextFile(root + '/tests/fixtures/later_panel.html');
const BOOK = '/books/english/mini-en/reader/';
const ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36';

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
function drain(stream, sink) {
  (async () => {
    const r = stream.pipeThrough(new TextDecoderStream()).getReader();
    for (;;) { const {value, done} = await r.read(); if (done) break; sink.push(value); }
  })();
}
async function hub() {
  const port = freePort(), log = [];
  const proc = new Deno.Command(PY, {args: ['tests/cardkit_harness.py', 'serve', TMP, String(port)],
                                     cwd: root, stdout: 'piped', stderr: 'piped'}).spawn();
  drain(proc.stdout, log); drain(proc.stderr, log);
  const base = `http://127.0.0.1:${port}`;
  const until = Date.now() + 60000;
  for (;;) {
    try { const r = await fetch(base + '/__activity'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
    if (Date.now() > until) throw Error('the hub did not start:\n' + log.join(''));
    await sleep(250);
  }
  return {proc, base, log};
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const errors = [];
function watch(page, label) {
  page.on('pageerror', e => errors.push(`${label}: pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error') errors.push(`${label}: console: ${m.text()}`); });
  page.on('response', r => { if (r.status() >= 400) errors.push(`${label}: answered ${r.status()}: ${new URL(r.url()).pathname}`); });
}
async function shot(page, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: true});
  console.log('  shot', `${SHOTS}/${name}.png`);
}
async function scene(name, fn) {
  console.log('\n' + name);
  try { await fn(); }
  catch (e) { const said = String(e && e.message || e).split('\n').slice(0, 3).join(' | '); failures.push(name + ' -- ' + said); console.log('  !! ' + said); }
}
const nrows = page => page.evaluate(() => document.querySelectorAll('.lp-body li.lr').length);
const rowsAre = (page, n) => page.waitForFunction(n => document.querySelectorAll('.lp-body li.lr').length === n, n, {timeout: 15000});
// what the page draws of the sender's group and its rows
const drawn = (page, sender = 'Example Reader') => page.evaluate(sender => {
  const g = [...document.querySelectorAll('.lp-gh-out')].find(h => h.querySelector('.lp-gname').textContent === sender);
  const sec = g && g.closest('.lp-group');
  const name = g && g.querySelector('.lp-gname');
  return {
    title: name ? name.textContent : null, titleHref: name && name.tagName === 'A' ? name.getAttribute('href') : null,
    from: g && g.querySelector('.lp-gfrom') ? g.querySelector('.lp-gfrom').textContent : null,
    meta: g && g.querySelector('.lp-gm') ? g.querySelector('.lp-gm').textContent : null,
    rows: sec ? [...sec.querySelectorAll('li.lr')].map(li => {
      const t = li.querySelector('.lr-text'), out = li.querySelector('a.lr-out');
      return {text: t.textContent, lang: t.getAttribute('lang'), dir: t.getAttribute('dir'),
              place: (li.querySelector('.lr-place') || {}).textContent || '', go: li.querySelectorAll('.lr-go').length,
              card: li.querySelectorAll('.lr-card').length, out: out ? [out.textContent, out.getAttribute('href')] : null};
    }) : [],
    scripted: [...document.querySelectorAll('a[href]')].filter(a => /^\s*(javascript|data|vbscript):/i.test(a.getAttribute('href'))).length,
  };
}, sender);
const SENT = ['لبخند زدن', 'کتاب‌فروشی', 'دیروز به بازار رفتیم.', 'in bocca al lupo', 'la biblioteca'];

const bin = Deno.env.get('CHROME_BIN');
const configBefore = (await run(PY, ['-c', OWN])).out;
const built = await run(PY, ['tests/cardkit_harness.py', 'build', TMP]);
if (built.code) throw Error('the toolbox could not be built:\n' + built.err);
const H = await hub();
const base = H.base;
let browser, dev;
const post = async (path, body, type = 'application/json') => {
  const r = await fetch(base + path, {method: 'POST', headers: {'Content-Type': type}, body});
  return {status: r.status, json: await r.json().catch(() => null)};
};
try {
browser = await chromium.launch({executablePath: bin, headless: true});

/* ================= a) the page on a computer ================= */
await scene('a) /later/ on a computer: sent, drawn, read, copied, imported, dropped', async () => {
  const ctx = await browser.newContext({viewport: {width: 1280, height: 800}, permissions: ['clipboard-read', 'clipboard-write']});
  const page = await ctx.newPage();
  watch(page, 'computer page');
  await page.goto(base + '/later/');
  await page.waitForSelector('.lp-empty');
  assert(await page.locator('.lp-import').isVisible(), 'Import… is there on an empty list');
  assert(!(await page.locator('.lp-test').isVisible()), 'beside Test myself, which is not (nothing to test)');

  const sent = await post('/__later/receive?by=Linux%20computer', SAMPLE, MIME);
  eq([sent.status, sent.json.added, sent.json.source.name], [200, 5, 'Example Reader'], 'POST /__later/receive takes the sample: 5 added from Example Reader');
  const book = {id: 'later:book:' + BOOK + ':1.1-1ac09deff425:0:x1', kind: 'book', ref: BOOK, lang: 'en', glossLang: 'fa', title: 'Mini',
                at: Date.now() / 1000, where: {sub: '1.1-1ac09deff425', k: 0, para: '1:1', label: '1.1', chapter: 'Chapter 1'},
                text: 'wound the clock', en: 'bound the watch', sentence: 'He wound the clock.', sentenceEn: 'ساعت را کوک کرد.'};
  eq((await post('/__later', JSON.stringify({by: 'test', ops: [{op: 'add', record: book}]}))).status, 200, 'and a book\'s flag with a sentence\'s translation');

  await page.reload();
  await rowsAre(page, 6);
  const d = await drawn(page);
  eq([d.title, d.titleHref, d.from], ['Example Reader', 'https://example.org/reader', 'from another app'],
     'one group for the sender: its name, linked to its own link, and «from another app» under it');
  eq(d.meta, 'Persian · 5 chunks', 'its count beside it, as a book\'s group has');
  eq(d.rows.map(r => r.text), SENT, 'the rows in the order the file sent them');
  eq(d.rows.map(r => [r.lang, r.dir]), [['fa', 'rtl'], ['fa', 'rtl'], ['fa', 'rtl'], ['it', 'ltr'], ['it', 'ltr']],
     'each text in its own language and direction');
  eq(d.rows.map(r => r.place), ["Tuesday's conversation", "Tuesday's conversation", '', 'Italian idioms', ''],
     'the group where a book\'s flag shows its chapter');
  eq(d.rows.map(r => r.go + r.card), [0, 0, 0, 0, 0], 'no ▶ and no + card: an outside flag has no place in Parseh');
  eq(d.rows.map(r => r.out), [null, ['Open in Example Reader', 'https://example.org/reader/item/119'], null, null, null],
     '«Open in Example Reader» for the https link only: a custom scheme is not drawn outside the app, javascript: never');
  eq(d.scripted, 0, 'no link of the page runs a script');
  assert(/6 chunks in 2 books and videos/.test(await page.locator('.lp-status').innerText()), 'the status counts them with the rest');

  // the sentence's translation, under the sentence, in the gloss's language
  const row = page.locator('li.lr', {hasText: 'لبخند زدن'});
  await row.locator('.lr-gl').click();
  const se = await row.evaluate(li => { const s = li.querySelector('.lr-sentence'), e = li.querySelector('.lr-sentence-en');
    return {s: s && s.textContent, e: e && e.textContent, lang: e && e.getAttribute('lang'), below: !!(s && e && (s.compareDocumentPosition(e) & 4)),
            vis: !!(e && e.getBoundingClientRect().height)}; });
  eq(se, {s: 'وقتی دیدمش لبخند زد.', e: 'When I saw her, she smiled.', lang: 'en', below: true, vis: true},
     'a tap on the gloss shows the sentence and its translation under it');
  const brow = page.locator('li.lr', {hasText: 'wound the clock'});
  await brow.locator('.lr-gl').click();
  eq(await brow.locator('.lr-sentence-en').innerText(), 'ساعت را کوک کرد.', 'and a book\'s flag shows its own');
  eq(await brow.locator('.lr-go').count(), 1, 'which keeps its ▶');
  await shot(page, 'a-computer');

  // Copy the list, as a table
  await page.click('.lp-copy');
  await page.click('.lp-fmt:nth-child(2)');
  const table = (await page.evaluate(() => navigator.clipboard.readText())).split('\n');
  const line = table.find(l => l.startsWith('لبخند زدن')).split('\t');
  eq([line.length, line[6], line[7], line[10], line[11]], [12, '', 'Example Reader', 'When I saw her, she smiled.', "Tuesday's conversation"],
     'Copy the list: the table has the sentence\'s translation and the group as columns');

  // Test myself, I know it, Undo; ✕ and Undo
  await page.click('.lp-test');
  const it = page.locator('li.lr', {hasText: 'in bocca al lupo'});
  await it.locator('.lr-hit').click();
  await it.locator('.lr-know').click();
  await rowsAre(page, 5);
  await page.click('.ls-undo');
  await rowsAre(page, 6);
  assert(true, 'Test myself: «I know it» takes an outside flag off, and Undo puts it back');
  await page.click('.lp-test');
  await page.locator('li.lr', {hasText: 'la biblioteca'}).locator('.lr-x').click();
  await rowsAre(page, 5);
  // the page sends its change a moment after it is made (lib/later.js kick)
  let tomb = false;
  for (let i = 0; i < 40 && !tomb; i++) {
    const door = (await (await fetch(base + '/__later?all=1&tomb=1')).json()).items;
    tomb = door.some(e => e.gone && e.kind === 'outside' && e.ref === '@org.example.reader');
    if (!tomb) await sleep(250);
  }
  assert(tomb, '✕ leaves a tombstone of the kind on the computer');
  await page.click('.ls-undo');
  await rowsAre(page, 6);

  // Import…: two files at once, one refused in its words
  const [chooser] = await Promise.all([page.waitForEvent('filechooser'), page.click('.lp-import')]);
  eq([chooser.isMultiple()], [true], 'Import… asks for several files at once');
  await chooser.setFiles([FIX + 'other-sender.parseh-later.json', FIX + 'refused-version-2.parseh-later.json']);
  await page.waitForFunction(() => document.querySelectorAll('.lp-imported li.lp-imp-ok, .lp-imported li.lp-imp-bad').length === 2, null, {timeout: 15000});
  eq(await page.$$eval('.lp-imported li', ls => ls.map(l => l.textContent)),
     ['other-sender.parseh-later.json: 1 added from Example Notes',
      'refused-version-2.parseh-later.json: made for a newer Parseh (version 2); this one reads version 1'],
     'the page says per file what happened');
  await rowsAre(page, 7);
  assert(await page.locator('.lp-gname', {hasText: 'Example Notes'}).count() === 1, 'and draws the new sender\'s group');

  // a file dropped on the list
  const dropped = JSON.stringify({format: 'parseh-later', version: 1, source: {id: 'org.example.drop', name: 'Example Drop'},
                                  entries: [{lang: 'it', text: 'buongiorno', en: 'good morning'}]});
  await page.evaluate(text => {
    const dt = new DataTransfer();
    dt.items.add(new File([text], 'dropped.parseh-later.json', {type: 'application/vnd.parseh.later+json'}));
    const v = document.querySelector('.lp-view');
    v.dispatchEvent(new DragEvent('dragover', {dataTransfer: dt, bubbles: true, cancelable: true}));
    v.dispatchEvent(new DragEvent('drop', {dataTransfer: dt, bubbles: true, cancelable: true}));
  }, dropped);
  await rowsAre(page, 8);
  eq(await page.$$eval('.lp-imported li', ls => ls.map(l => l.textContent)), ['dropped.parseh-later.json: 1 added from Example Drop'],
     'a file dropped on the list is imported the same way');
  await ctx.close();
});

/* ================= b) the phone's layout ================= */
await scene('b) /later/ in the phone\'s layout, by touch', async () => {
  const ctx = await browser.newContext({viewport: {width: 390, height: 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: ANDROID});
  await ctx.addCookies([{name: 'parseh_mode', value: 'mobile', url: base}]);
  await ctx.addInitScript(() => { try { localStorage.setItem('parseh_mode', 'mobile'); } catch (e) {} });
  const page = await ctx.newPage();
  watch(page, 'phone page');
  await page.goto(base + '/later/');
  await rowsAre(page, 8);
  eq(await page.evaluate(() => getComputedStyle(document.querySelector('.parseh-bar[data-layout=mobile]')).display !== 'none'), true, 'the mobile layout');
  const d = await drawn(page);
  // a) took «in bocca al lupo» and then «la biblioteca» off and put them back with Undo: put back is flagged now, so they lead
  eq([d.title, d.from, d.rows.map(r => r.text), d.rows.map(r => r.go)],
     ['Example Reader', 'from another app', ['la biblioteca', 'in bocca al lupo', 'لبخند زدن', 'کتاب‌فروشی', 'دیروز به بازار رفتیم.'], [0, 0, 0, 0, 0]],
     'the sender\'s group, its rows (the last put back first), no ▶');
  assert(await page.locator('.lp-import').isVisible(), 'Import… is there');
  const row = page.locator('li.lr', {hasText: 'دیروز به بازار رفتیم.'});
  await row.locator('.lr-gl').tap();
  eq(await row.locator('.lr-sentence-en').innerText(), 'Yesterday we went to the market.', 'a tap shows the sentence\'s translation');
  const x = await row.locator('.lr-x').boundingBox();
  assert(x.height >= 40, `✕ is a finger's height (${Math.round(x.height)} px)`);
  eq(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'nothing sideways');
  await shot(page, 'b-phone');
  await ctx.close();
});

/* ================= c) a reader's sidebar, everything ================= */
await scene('c) a reader\'s sidebar showing everything', async () => {
  const ctx = await browser.newContext({viewport: {width: 1280, height: 800}});
  await ctx.route(/\/later-fixture\//, route => route.fulfill({status: 200, contentType: 'text/html', body: FIXTURE}));
  const page = await ctx.newPage();
  watch(page, 'sidebar');
  await page.goto(base + '/later-fixture/');
  await page.waitForFunction(() => window.ParsehLater && window.__panel);
  await page.evaluate(() => {
    const L = window.__adapter.locate;
    window.__adapter.locate = r => { window.__log.push('locate:' + r.id); return L(r); };
  });
  await page.evaluate(() => ParsehLater.ready());
  await page.click('.later-btn');
  await page.waitForSelector('.lp-wrap:not([hidden]) .lp-panel');
  await page.click('.lp-sc:nth-child(2)');
  await page.waitForSelector('.lp-panel .lp-gh-out');
  await sleep(300);
  const d = await drawn(page);
  eq([d.title, d.rows.length, d.rows.map(r => r.go).reduce((a, b) => a + b, 0)], ['Example Reader', 5, 0], '«everything» lists the sender\'s group, with no ▶');
  const log = await page.evaluate(() => window.__log);
  eq(log.filter(l => /later:outside:/.test(l)), [], 'and the page is never asked where an outside flag is, nor to go there');
  assert(log.some(l => l.startsWith('locate:later:book:')), 'while its own book\'s flag is located');
  await ctx.close();
});

/* ================= d) through the launcher, the app mode ================= */
await scene('d) the app mode, through the launcher, in the four forms', async () => {
  dev = await startDevice({form: FORMS4[0], tree: 'empty', headless: true, browser});
  watch(dev.page, 'device');
  const shared = await dev.share(SAMPLE, 'sample.parseh-later.json');
  eq(shared.toast, 'Added to Review later: 5 from Example Reader', 'Share into Parseh: the inbox, the poke, and the toast the app shows');
  eq([...Deno.readDirSync(dev.inbox)].map(e => e.name), [], 'the file was taken from the inbox');
  const again = await dev.share(SAMPLE, 'again');
  eq(again.toast, 'Already in Review later: 5 from Example Reader', 'the same file again changes nothing, and says so');
  const bad = await dev.share(await Deno.readFile(FIX + 'refused-version-2.parseh-later.json'), 'newer');
  eq(bad.toast, 'made for a newer Parseh (version 2); this one reads version 1', 'a refused file: the toast says why');
  for (const form of FORMS4) {
    await dev.turn(form);
    await dev.open('/later/');
    await settle(dev.page, 1500);
    await rowsAre(dev.page, 5);
    const d = await drawn(dev.page);
    eq([d.title, d.from, d.rows.map(r => r.text)], ['Example Reader', 'from another app', SENT], `${form}: the sender's group and its rows`);
    eq(d.rows.map(r => r.out && r.out[1]), ['exreader://item/118', 'https://example.org/reader/item/119', null, null, null],
       `${form}: in the app a custom-scheme link is drawn as «Open in Example Reader», javascript: never`);
    eq(d.scripted, 0, `${form}: no link runs a script`);
    const n = await dev.page.$$eval('.lp-notice .lp-notice-t', ls => ls.map(l => l.textContent));
    eq(n, ['A file sent to Review later could not be read: made for a newer Parseh (version 2); this one reads version 1.'],
       `${form}: the refused file is said on Review later`);
    const row = dev.page.locator('li.lr', {hasText: 'لبخند زدن'});
    await row.locator('.lr-gl').tap();
    eq(await row.locator('.lr-sentence-en').innerText(), 'When I saw her, she smiled.', `${form}: a tap shows the sentence's translation`);
    eq(await dev.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true, `${form}: nothing sideways`);
    await shot(dev.page, 'd-' + form);
  }
  await dev.page.locator('.lp-dismiss').tap();
  await dev.page.waitForFunction(() => !document.querySelector('.lp-notice'));
  const left = await (await fetch(dev.base + '/__later/inbox', {headers: {Cookie: 'parseh_app_key=' + dev.key}})).json();
  eq(left.refused, [], 'Dismiss deletes the refused file');

  // Import… in the app: the device's own chooser (ParsehBridge.pickFile)
  dev.queueFiles([FIX + 'other-sender.parseh-later.json']);
  await dev.page.locator('.lp-import').tap();
  await dev.page.waitForSelector('.lp-imported li.lp-imp-ok');
  eq(await dev.page.$$eval('.lp-imported li', ls => ls.map(l => l.textContent)), ['other-sender.parseh-later.json: 1 added from Example Notes'],
     'Import… in the app goes through the device\'s chooser');
  assert(dev.calls.some(c => c.method === 'pickFile' && /parseh\.later\+json/.test(c.args)), 'which was asked for the type');
  await rowsAre(dev.page, 6);

  // shared while Parseh was not running: kept, and taken at the next start
  await dev.server.stop();
  const away = await dev.share(new TextEncoder().encode(JSON.stringify({format: 'parseh-later', version: 1,
    source: {id: 'org.example.reader', name: 'Example Reader'}, entries: [{lang: 'it', text: 'arrivederci'}]})), 'away');
  eq(away.toast, 'Saved for Review later; Parseh adds it when it next opens', 'the server not running: the app says it is saved for later');
  eq([...Deno.readDirSync(dev.inbox)].filter(e => e.isFile).length, 1, 'and the file waits in the inbox');
  await dev.server.start();
  let taken = false;
  for (let i = 0; i < 40 && !taken; i++) { taken = ![...Deno.readDirSync(dev.inbox)].some(e => e.isFile); if (!taken) await sleep(250); }
  assert(taken, 'the server takes it when it starts');
  const items = (await (await fetch(dev.base + '/__later?all=1', {headers: {Cookie: 'parseh_app_key=' + dev.key}})).json()).items;
  assert(items.some(e => e.text === 'arrivederci' && e.kind === 'outside' && e.by === 'Launcher phone'), 'as an outside flag, by this device');
});
} finally {
  try { if (dev) await dev.close(); } catch (_) {}
  try { if (browser) await browser.close(); } catch (_) {}
  try { H.proc.kill('SIGTERM'); await H.proc.status; } catch (_) {}
}

/* ================= e) nothing went wrong ================= */
console.log('\ne) nothing went wrong');
const said = H.log.join('');
const tb = /Traceback \(most recent call last\)/.test(said);
if (tb) failures.push('the server wrote a traceback:\n' + said.slice(said.indexOf('Traceback'), said.indexOf('Traceback') + 1500));
else { passed++; console.log('  ok no server traceback'); }
// provoked here: the refused imports (400) and what a device's page asked while its server was stopped on purpose;
// a browser's console line for a failed load is paired with an `answered` line naming the address
const provoked = e => /status of 400|answered 400: \/__later\/receive|device: console: .*ERR_CONNECTION_REFUSED/.test(e);
// a console «Failed to load resource: 404» with no `answered 404` line beside it is a request Playwright does not
// report: the browser's own /favicon.ico (no Parseh page links an icon of that name, and the server has none)
const answered404 = errors.some(e => / answered 404: /.test(e));
const real = errors.filter(e => !provoked(e) && !(!answered404 && /Failed to load resource: the server responded with a status of 404/.test(e)));
if (real.length) failures.push('the pages logged errors:\n  ' + real.join('\n  '));
else { passed++; console.log('  ok no page threw or logged an error but the refusals provoked here'); }
const configAfter = (await run(PY, ['-c', OWN])).out;
if (configAfter !== configBefore) failures.push('the checkout\'s config/ changed');
else { passed++; console.log('  ok the checkout\'s config/ as it was'); }
await Deno.remove(TMP, {recursive: true}).catch(() => {});
if (failures.length) {
  console.log('\n' + failures.length + ' FAILED:\n  ' + failures.join('\n  '));
  Deno.exit(1);
}
console.log(`\nall ${passed} checks passed`);
