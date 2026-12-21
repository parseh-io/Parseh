// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium, webkit } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_pair_topics.mjs
//      WORDS_SHOTS=<dir> saves the screenshots; WEBKIT=1 also drives the phone's pages in WebKit (Safari's engine,
//      PLAYWRIGHT_BROWSERS_PATH pointing at an installed one)
//
// a0.8.1, LANE E: THE WORDS DOOR'S PAIR AND ITS TOPICS, DRIVEN on the REAL hub (tests/words_pair_harness.py: an
// English book glossed in English, words/en-en/ and words/xx-en/ left on disk, a Spanish-English pack whose largest
// topic is "Islam"), with a mouse at 1280x800 and a finger at 390x844 (the mobile mode):
//
//  a) NEVER ONE LANGUAGE TWICE (8.2): the door's rows link no pair of one language and none of a language removed;
//     the English row goes to English-Italian; on the chooser, every language chosen as the one learned leaves the
//     other side without it, and choosing the language of the meanings as the one learned swaps the two; each side
//     says what it is; nothing moves until "Open …"; the arrow keys on a select move nothing either
//  b) NO DEAD END (8.3): /words/en-en/ (and its study page, and xx-en) stays at its address and is the chooser with
//     its line; "Open …" leaves it; the stored language (parseh_lang = en) opens English-Italian, not en-en; the
//     pair whose state cannot be had still draws the chooser; words/en-en/pair.json is unchanged and nothing is
//     written of the refused pair; the hub's Words count leaves the refused folder out
//  c) THE TOPICS (9.2): everyday first, the book's own by its title, the sensitive ones last -- on the card, on the
//     Levels card's topic select, the same order; "Islam" still offered and studied
//  d) THE TOPICS' MENU (9.3): folded on arrival with how many; the topic chosen for "Study these" named on the
//     folded heading, dropped by its own button; opened by the keyboard alone; open again after a reload on this
//     device, folded in another; three letters leave the matching topics; the book found by its title without its
//     accent or its case; "no topic matches"; emptied, the whole list back; Escape empties it; the list scrolls
//     inside itself
//  e) A PHONE: the same, nothing sideways, the controls a finger's height; WebKit too when asked
//  i) NOTHING WENT WRONG: no page error, no traceback, the checkout's config/ as it was
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-words-pair-'});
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
const built = await run(PY, ['tests/words_pair_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
const log = [];
const PORT = freePort();
const hub = new Deno.Command(PY, {args: ['tests/words_pair_harness.py', 'serve', TMP, String(PORT)], cwd: root, stdout: 'piped', stderr: 'piped'}).spawn();
drain(hub.stdout, log); drain(hub.stderr, log);
const B = `http://127.0.0.1:${PORT}`;
for (const t = Date.now();;) {
  try { const r = await fetch(B + '/__activity'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
  if (Date.now() - t > 90000) throw Error('the hub did not start:\n' + log.join(''));
  await sleep(250);
}
const KNOWN = [/\/mt\/(en-en|engine)\/meta\.json/, /Failed to load resource: the server responded with a status of (404|500)/];
const errors = [];
function watch(page, label) {
  // WebKit says a request a navigation cut off -- lib/prefs.js's /__prefs, whose promise is caught -- as a page error
  // "… due to access control checks."; it is no fault of the page (Chromium says nothing)
  page.on('pageerror', e => { if (!/__prefs due to access control checks/.test(e.message)) errors.push(`${label}: pageerror: ${e.message}`); });
  page.on('console', m => { if (m.type() === 'error' && !KNOWN.some(k => k.test(m.text()))) errors.push(`${label}: console: ${m.text()}`); });
}
async function shot(page, name, full = false) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: full});
}
const readTree = async rel => { try { return await Deno.readTextFile(`${TMP}/${rel}`); } catch (_) { return null; } };
async function until(f, ms = 10000, what = '') {
  const t = Date.now();
  for (;;) { const v = await f(); if (v) return v; if (Date.now() - t > ms) throw Error('FAIL: timed out waiting for ' + what); await sleep(100); }
}
const bin = Deno.env.get('CHROME_BIN');
let browser, failure;
async function ctxOf(engine, kind, lang, noWorker, dark) {
  // a phone and a tablet are both the mobile mode, a finger on a touch screen
  const phone = kind === 'phone' || kind === 'tablet';
  const opts = phone ? {viewport: kind === 'tablet' ? {width: 820, height: 1180} : {width: 390, height: 844},
    deviceScaleFactor: 2, isMobile: engine === browser, hasTouch: true,
    userAgent: engine === browser ? ANDROID : undefined} : {viewport: {width: 1280, height: 800}};
  if (!opts.userAgent) delete opts.userAgent;
  if (noWorker) opts.serviceWorkers = 'block';
  if (dark) opts.colorScheme = 'dark';
  const ctx = await engine.newContext(opts);
  await ctx.addCookies([{name: 'parseh_mode', value: phone ? 'mobile' : 'browser', url: B}]);
  await ctx.addInitScript(([m, l, d]) => {
    try { localStorage.setItem('parseh_mode', m); if (d) localStorage.setItem('parseh_theme', 'dark'); if (l && !localStorage.getItem('parseh_lang')) localStorage.setItem('parseh_lang', l); } catch (e) {}
  }, [phone ? 'mobile' : 'browser', lang || '', !!dark]);
  return ctx;
}
async function open(ctx, path, label) {
  const page = await ctx.newPage();
  watch(page, label || path);
  await page.goto(B + path);
  return page;
}
const sideways = page => page.evaluate(() => document.scrollingElement.scrollWidth - innerWidth);
const glossCodes = page => page.$$eval('[data-ch-gloss] option', os => os.map(o => o.value));
const chooserReady = page => page.waitForFunction(() => {
  const o = document.querySelector('[data-ch-gloss] option'); return o && / — /.test(o.textContent);
});

async function pairs(engine, kind, tag) {
  const ctx = await ctxOf(engine, kind);
  console.log(`a) never one language twice (${tag})`);
  let page = await open(ctx, '/words/?all', 'door ' + tag);
  await page.waitForSelector('.wd-langs');
  const hrefs = await page.$$eval('a[href^="/words/"]', as => as.map(a => a.getAttribute('href')));
  eq(hrefs.filter(h => /\/words\/([a-z]{2,3})(\.[a-z0-9]+)?-\1\//.test(h) || /xx-/.test(h)), [],
    'the door links no pair of one language and none of a language removed');
  eq(await page.getAttribute('a[data-pick="en"]', 'href'), '/words/en-it/', 'English goes to English-Italian, not to itself');
  eq(await page.textContent('[data-wd-chooser] .wd-h2'), 'Choose the pair', 'the door opens with the chooser');
  const labels = await page.$$eval('.wd-ch-row > span', s => s.map(x => x.textContent));
  eq(labels, ['The language I learn', 'The language the meanings are shown in'], 'each side says what it is');
  await chooserReady(page);
  const learned = await page.$$eval('[data-ch-lang] option', os => os.map(o => o.value));
  eq(learned.length, 12, 'every language of the registry can be learned');
  // EVERY ORDER: each language learned, then each language of the meanings -- never the same, the button the pair
  for (const L of learned) {
    await page.selectOption('[data-ch-lang]', L);
    const G = await glossCodes(page);
    if (G.includes(L)) throw Error('FAIL: ' + L + ' offered as its own meanings');
    for (const g of G) {
      await page.selectOption('[data-ch-gloss]', g);
      const h = await page.getAttribute('[data-ch-go]', 'href');
      if (h !== `/words/${L}-${g}/`) throw Error(`FAIL: ${L} then ${g} opens ${h}`);
    }
  }
  passed++; console.log('  ok', learned.length + ' languages learned, each with every other for its meanings, never itself');
  await page.selectOption('[data-ch-lang]', 'fa');
  await page.selectOption('[data-ch-gloss]', 'it');
  await page.selectOption('[data-ch-lang]', 'it');
  eq([await page.inputValue('[data-ch-lang]'), await page.inputValue('[data-ch-gloss]')], ['it', 'fa'],
    'Italian chosen to learn while the meanings were in Italian: the two change places');
  eq(page.url(), B + '/words/?all', 'nothing moved before "Open …"');
  await chooserReady(page);
  const said = await page.$eval('[data-ch-gloss]', s => [...s.options].find(o => o.value === 'en').textContent);
  eq(said, 'English — a pack is here', 'a language of the meanings says what is here for the pair');
  if (kind === 'desk') {
    // the keyboard alone: the arrows move the choice, never the page
    await page.focus('[data-ch-lang]');
    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('ArrowDown');
    await sleep(300);
    eq(page.url(), B + '/words/?all', 'the arrow keys on a select move nothing');
  }
  await shot(page, `a-door-chooser-${tag}`);
  await page.close();

  console.log(`b) no dead end (${tag})`);
  const pairBefore = await readTree('words/en-en/pair.json');
  for (const [addr, why] of [['/words/en-en/', 'English cannot be learned with its meanings shown in English'],
                             ['/words/en-en/study', 'English cannot be learned'],
                             ['/words/xx-en/', 'no language with the code “xx”']]) {
    page = await open(ctx, addr, addr + ' ' + tag);
    await page.waitForSelector('[data-wd-why]');
    await sleep(600);                                           // the door would have sent it on by now
    eq(page.url(), B + addr, addr + ' stays where it was asked');
    assert((await page.textContent('[data-wd-why]')).includes(why), addr + ' says why: ' + why);
    assert(await page.isVisible('[data-ch-go]'), addr + ' offers a pair to open');
    if (addr === '/words/en-en/') {
      eq(await page.inputValue('[data-ch-lang]'), 'en', 'the chooser starts from the language asked to learn');
      await chooserReady(page);
      assert(!(await glossCodes(page)).includes('en'), 'and does not offer English for its meanings');
      await shot(page, `b-en-en-${tag}`);
      await Promise.all([page.waitForURL(B + '/words/en-it/'), page.click('[data-ch-go]')]);
      await page.waitForSelector('[data-wd-chooser] summary');
      eq((await page.textContent('[data-ch-pair]')).trim(), 'English, its meanings shown in Italian', 'out, on the pair chosen');
      eq(await page.evaluate(() => localStorage.getItem('parseh_lang')), 'en', 'the language learned is kept');
    }
    await page.close();
  }
  eq(await readTree('words/en-en/pair.json'), pairBefore, 'words/en-en/pair.json is as it was');
  const enen = [];
  for await (const e of Deno.readDir(`${TMP}/words/en-en`)) enen.push(e.name);
  eq(enen.sort(), ['pair.json', 'schedule'], 'nothing more was written of the refused pair');
  // the stored language, English: the door opens English-Italian
  page = await open(ctx, '/words/', 'stored ' + tag);
  await page.waitForURL(B + '/words/en-it/');
  passed++; console.log('  ok the stored language (English) opens English-Italian, never en-en');
  // a pair page whose state cannot be had still has the chooser.  Its own context, with no offline worker: a
  // phone's page fetches through the worker, whose requests no route of Playwright's sees
  {
    const fctx = await ctxOf(engine, kind, '', true);
    await fctx.route('**/words/api/state?*', r => r.fulfill({status: 500, contentType: 'application/json',
      body: '{"ok": false, "error": "the state could not be read"}'}));
    const fp = await open(fctx, '/words/en-it/', 'state fails ' + tag);
    await fp.waitForSelector('[data-wd-chooser] [data-wd-why]');
    eq(await fp.textContent('[data-wd-why]'), 'the state could not be read', 'a pair whose state fails: its reason, and the chooser');
    assert(await fp.isVisible('[data-ch-go]'), 'with a pair to open');
    await fctx.close();
  }
  // a pair with no pack and no sentences (German): the chooser there too, folded to its line
  await page.goto(B + '/words/de-en/');
  await page.waitForSelector('[data-wd-chooser] summary');
  await page.click('[data-wd-chooser] summary');
  assert(!(await page.isVisible('[data-ch-go-row]')), 'on its own pair, nothing to open until another pair is chosen');
  await page.selectOption('[data-ch-gloss]', 'it');
  eq(await page.getAttribute('[data-ch-go]', 'href'), '/words/de-it/', 'then the button opens it');
  eq(await sideways(page), 0, 'nothing sideways');
  await shot(page, `b-pair-chooser-open-${tag}`);
  await page.close();
  await ctx.close();
}

async function topics(engine, kind, tag) {
  console.log(`c) the topics' order (${tag})`);
  const ctx = await ctxOf(engine, kind);
  let page = await open(ctx, '/words/es-en/', 'es ' + tag);
  await page.waitForSelector('[data-wd-topics-card]');
  const card = await page.$$eval('[data-wd-topics-card] li[data-topic]', ls => ls.map(l => l.querySelector('.wd-rname').textContent));
  eq(card, ['food', 'family', 'animal', 'motion (verbs)', 'Cien años de soledad', 'astronomy', 'heraldry', 'Islam', 'war'],
    'everyday first, the book by its title, the rest, the sensitive ones last');
  // a0.8.5 (seven points, 5): the Levels card's Topic select is gone; "What to study" lists the topics in the card's order
  await page.click('[data-wd-choice-line] [data-wd-choose]');
  await page.waitForSelector('[data-wd-what] .wd-wt-row[data-topic]');
  const sel = await page.$$eval('[data-wd-what] .wd-wt-row[data-topic] .wd-wt-name', ns => ns.map(n => n.textContent));
  eq(sel.slice(1), card, '"What to study": every topic, then the topics in the card\'s order');
  eq(sel[0], 'Every topic', 'every topic a choice like the others, first');
  console.log(`d) the topics' menu (${tag})`);
  assert(await page.isHidden('[data-wd-tp-panel]'), 'folded on arrival');
  eq((await page.textContent('[data-wd-tp-toggle]')).trim(), 'Topics · 9', 'its heading says how many');
  eq(await page.getAttribute('[data-wd-tp-toggle]', 'aria-expanded'), 'false', 'and says it is folded');
  await page.click('[data-wd-what] .wd-wt-row[data-topic="Islam"] .wd-wt-topic');
  await page.click('[data-wd-ch-go]');
  await page.waitForFunction(() => /^Studying: Islam, every level/.test(document.querySelector('[data-wd-choice-line] [data-wd-choice-said]')?.textContent || ''));
  assert(true, 'a topic chosen: the Study card says it ("Studying: Islam, every level: …")');
  await page.locator('[data-wd-topics-card]').scrollIntoViewIfNeeded();
  await shot(page, `d-topics-folded-chosen-${tag}`);
  await page.click('[data-wd-choice-line] [data-wd-choose]');
  await page.waitForSelector('[data-wd-what] .wd-wt-row[data-topic=""] .wd-wt-topic');
  await page.click('[data-wd-what] .wd-wt-row[data-topic=""] .wd-wt-topic');
  await page.click('[data-wd-ch-go]');
  await page.waitForFunction(() => /^Studying: Every topic, every level/.test(document.querySelector('[data-wd-choice-line] [data-wd-choice-said]')?.textContent || ''));
  assert(true, 'Every topic chosen again: Study takes every topic');
  if (kind !== 'desk') await page.tap('[data-wd-tp-toggle]');
  else { await page.focus('[data-wd-tp-toggle]'); await page.keyboard.press('Enter'); }
  assert(await page.isVisible('[data-wd-tp-find]'), kind !== 'desk' ? 'a tap opens it' : 'the keyboard alone opens it');
  const list = await page.$eval('.wd-tp-list', u => getComputedStyle(u).overflowY);
  eq(list, 'auto', 'a long list scrolls inside itself');
  if (kind === 'desk') { await page.keyboard.press('Tab'); eq(await page.evaluate(() => document.activeElement.getAttribute('data-wd-tp-find')), '', 'the search is the next stop of the keyboard'); }
  else await page.tap('[data-wd-tp-find]');
  const shown = () => page.$$eval('[data-wd-topics-card] li[data-topic]:not([hidden]) .wd-rname', ls => ls.map(l => l.textContent));
  await page.keyboard.type('isl');
  eq(await shown(), ['Islam'], 'three letters leave the matching topics');
  await page.fill('[data-wd-tp-find]', '');
  await page.keyboard.type('CIEN ANOS');
  eq(await shown(), ['Cien años de soledad'], 'a book is found by its title, whatever its case and accents');
  await page.locator('[data-wd-topics-card]').scrollIntoViewIfNeeded();
  await shot(page, `d-topics-search-${tag}`);
  await page.fill('[data-wd-tp-find]', '');
  await page.keyboard.type('zzz');
  eq(await shown(), [], 'nothing matches');
  eq(await page.textContent('[data-wd-tp-none]'), 'No topic matches “zzz”.', 'and it says so');
  await page.keyboard.press('Escape');
  eq((await shown()).length, 9, 'Escape empties the box: the whole list back');
  eq(await sideways(page), 0, 'nothing sideways');
  if (kind !== 'desk') {
    const h = await page.$eval('[data-wd-tp-toggle]', b => b.getBoundingClientRect().height);
    assert(h >= 44, 'the heading is a finger\'s height (' + h + ')');
  }
  await page.locator('[data-wd-topics-card]').scrollIntoViewIfNeeded();
  await shot(page, `d-topics-open-${tag}`);
  await page.reload();
  await page.waitForSelector('[data-wd-topics-card]');
  assert(await page.isVisible('[data-wd-tp-find]'), 'left open, it is open again on this device');
  const other = await ctxOf(engine, kind);
  const p2 = await open(other, '/words/es-en/', 'es other ' + tag);
  await p2.waitForSelector('[data-wd-topics-card]');
  assert(await p2.isHidden('[data-wd-tp-panel]'), 'and folded on another');
  await other.close();
  // Islam still a topic one studies
  const r = await page.evaluate(() => fetch('/words/api/next', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({code: 'es', gloss: 'en', filter: {topic: 'Islam'}})}).then(x => x.json()));
  assert(r.state === 'ok' && /^islam/.test(r.unit), 'Islam is still offered, and works as a filter (' + r.unit + ')');
  await page.close();
  await ctx.close();
}

// THE LOOK IN THE DARK, a right-to-left pair beside a left-to-right one: the chooser on Persian's page, opened and
// swapped, and the topics' menu folded, opened and searched -- read by a person, not asserted
async function looks(engine, kind, tag) {
  console.log(`e) the look, dark (${tag})`);
  const ctx = await ctxOf(engine, kind, '', false, true);
  const page = await open(ctx, '/words/fa-en/', 'dark fa ' + tag);
  await page.waitForSelector('[data-wd-chooser] summary');
  await page.click('[data-wd-chooser] summary');
  await page.selectOption('[data-ch-lang]', 'en');
  eq([await page.inputValue('[data-ch-lang]'), await page.inputValue('[data-ch-gloss]')], ['en', 'fa'], 'Persian\'s page, dark: the swap');
  eq(await sideways(page), 0, 'nothing sideways');
  await shot(page, `e-dark-rtl-chooser-${tag}`);
  await page.goto(B + '/words/es-en/');
  await page.waitForSelector('[data-wd-topics-card]');
  await page.locator('[data-wd-topics-card]').scrollIntoViewIfNeeded();
  await shot(page, `e-dark-topics-folded-${tag}`);
  await page.tap('[data-wd-tp-toggle]');
  await page.locator('[data-wd-topics-card]').scrollIntoViewIfNeeded();
  await shot(page, `e-dark-topics-open-${tag}`);
  await page.fill('[data-wd-tp-find]', 'soledad');
  eq(await page.$$eval('[data-wd-topics-card] li[data-topic]:not([hidden])', l => l.length), 1, 'searched in the dark too');
  await shot(page, `e-dark-topics-search-${tag}`);
  await ctx.close();
}

try {
  browser = await chromium.launch({executablePath: bin || undefined});
  // the hub's Words count leaves out the refused folder (en-en holds a word due)
  const ov = await (await fetch(B + '/words/api/overview')).json();
  eq(ov.languages.filter(L => L.glossed === L.code).map(L => L.code), [], 'no language is glossed in itself');
  for (const [kind, tag] of [['desk', 'computer'], ['phone', 'phone']]) {
    await pairs(browser, kind, tag);
    await topics(browser, kind, tag);
  }
  if (Deno.env.get('WEBKIT')) {
    let wk = null;
    try { wk = await webkit.launch(); } catch (e) { console.log('  WebKit did not launch: ' + String(e.message).split('\n')[0]); }
    if (wk) {
      const save = browser;
      browser = wk;
      try {
        for (const kind of ['phone', 'tablet']) {
          await pairs(wk, kind, 'webkit-' + kind);
          await topics(wk, kind, 'webkit-' + kind);
          await looks(wk, kind, 'webkit-' + kind);
        }
      } finally { browser = save; await wk.close(); }
    }
  }
} catch (e) { failure = e; }

console.log('i) nothing went wrong');
if (browser) await browser.close();
try { hub.kill('SIGTERM'); } catch (_) {}
await hub.status;
const fails = [];
try {
  eq(errors, [], 'no page threw or logged an error');
  const said = log.join('');
  assert(!/Traceback/.test(said), 'the server printed no traceback' + (/Traceback/.test(said) ? ': ' + said.slice(said.indexOf('Traceback'), said.indexOf('Traceback') + 600) : ''));
  eq((await run(PY, ['-c', OWN])).out, configBefore, 'the checkout\'s config/ is as it was');
} catch (e) { fails.push(String(e.message || e)); }
console.log('\n' + passed + ' checks passed');
if (failure) console.log(failure.stack || failure);
if (fails.length) console.log('\nFAILED:\n  ' + fails.join('\n  '));
await Deno.remove(TMP, {recursive: true}).catch(() => {});
Deno.exit(failure || fails.length ? 1 : 0);
