// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { assert, eq, until, failed, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/words_own_sentences.mjs
//      WORDS_SHOTS=<dir> saves the screenshots
//
// a0.8.5, YOUR OWN SENTENCES (the seven points: 6), DRIVEN on the REAL hub (tests/words_list_harness.py's tree: the
// Italian pack, the Persian one, and the Japanese fixture pack put beside them), with a mouse at 1280x800, a window of
// 820 px, and a finger at 390x844 and 320x640, in the light and the dark theme:
//
//  a) THE COMPUTER: Add a sentence; the two sides typed; Show the words: the pack's words marked, cane and banca
//     proposed ticked with their meaning and ties (drawn as lines); dorme ticked with a meaning of his own and tied by a
//     click; Save; the list shows it with its three words
//  b) EDIT: the same page, filled; banca's meaning changed to "bank"; saved
//  c) LEAVING asks once with a change; Save refused with no word ticked
//  d) THE PHONE (390 and 320): the word's panel a sheet from the foot that fits, the tying tap-then-tap inside it,
//     every control a finger's height; nothing wider than the screen
//  d2) THE SENTENCE MODEL ANSWERS LATE (its answer held): a word the person has tied or untied is theirs, never re-tied;
//     a meaning being typed keeps its box, its cursor and its letters
//  e) RIGHT TO LEFT (Persian, the prefix written apart one word) and JAPANESE (cut by the pack's own pieces)
//  f) A PACK REBUILT without banca's "bench": the sentence is kept, "Needs a look" first, the word's chip dashed
//  g) DELETE one (asks once), DELETE ALL (asks, says how many); every schedule as it was
//  h) NOTHING WENT WRONG: no page error, no traceback, the checkout's config/ as it was
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SHOTS = Deno.env.get('WORDS_SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'parseh-own-sent-'});
const td = new TextDecoder();
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Mobile Safari/537.36';
const PACKS = `import sys;sys.path.insert(0,"tests");import words_fixture as F, wordpack, os
wordpack.CORPUS_DIR=sys.argv[1]+"/corpus"
mode=sys.argv[2]
if mode=="ja":
    F.japanese(wordpack.path_for("ja","en")).close()
else:
    real=F.make
    def grab(p,lang,gloss,words,bands=None):
        for w in words:
            if w["key"]=="banca": w["trans"]=[("bank","bank",3,0)]
        return real(p,lang,gloss,words,bands)
    F.make=grab
    path=wordpack.path_for("it","en"); tmp=path+".new"
    F.italian(tmp).close(); os.replace(tmp,path)
print("ok")`;

const configBefore = (await run(PY, ['-c', OWN])).out;
const built = await run(PY, ['tests/words_list_harness.py', 'build', TMP]);
if (built.code) throw Error('the tree could not be built:\n' + built.err + built.out);
const ja = await run(PY, ['-c', PACKS, TMP, 'ja']);
if (ja.code) throw Error('the Japanese pack:\n' + ja.err);
// the hub over the tree this suite built (TMP): the launcher binds its port and keeps its log
const srv = await startServer({harness: 'tests/words_list_harness.py', args: ['serve', TMP, '{port}'], ready: '/__activity', ms: 90000});
const B = srv.base;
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
  page.on('dialog', d => { page.dialogs = (page.dialogs || 0) + 1; page.lastDialog = d.message(); d[page.dialogAnswer || 'dismiss'](); });
}
async function shot(page, name, full = true) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  // a full-page picture of a page scrolled down draws the sticky bar where the scroll left it: go to the top first
  if (full) { await page.evaluate(() => window.scrollTo(0, 0)); await page.waitForTimeout(150); }
  await page.screenshot({path: `${SHOTS}/${name}.png`, fullPage: full});
}
const api = async (path, body) => {
  const r = await fetch(B + path, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {});
  return await r.json();
};
let browser;
async function ctxOf(kind, theme) {
  const w = {phone: 390, small: 320}[kind];
  const phone = !!w;
  const opts = phone ? {viewport: {width: w, height: w === 320 ? 640 : 844}, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: ANDROID}
    : {viewport: {width: kind === 'narrow' ? 820 : 1280, height: 800}};
  opts.colorScheme = theme === 'dark' ? 'dark' : 'light';
  const ctx = await browser.newContext(opts);
  await ctx.addCookies([{name: 'parseh_mode', value: phone ? 'mobile' : 'browser', url: B}]);
  await ctx.addInitScript(([m, t]) => { try { localStorage.setItem('parseh_mode', m); localStorage.setItem('parseh_theme', 'auto'); } catch (e) {} },
                          [phone ? 'mobile' : 'browser', theme || '']);
  return ctx;
}
async function open(ctx, path, label) {
  const page = await ctx.newPage();
  watch(page, label || path);
  await page.goto(B + path);
  return page;
}
const SRC = 'Il cane dorme sulla banca del parco.', DST = 'The dog sleeps on the park bench.';
const schedules = async () => {
  const out = {};
  for await (const e of Deno.readDir(`${TMP}/words/it-en/schedule`)) out[e.name] = await Deno.readTextFile(`${TMP}/words/it-en/schedule/${e.name}`);
  return out;
};
const widest = page => page.evaluate(() => {
  const W = document.documentElement.clientWidth;
  return [...document.querySelectorAll('body *')].filter(e => e.getClientRects().length)
    .map(e => ({e: e.tagName + '.' + e.className, r: e.getBoundingClientRect().right})).filter(x => x.r > W + 1).slice(0, 5);
});
const small = (page, scope) => page.evaluate(s => [...document.querySelectorAll(s + ' button, ' + s + ' a.wd-btn, ' + s + ' input[type=text]')]
  .filter(b => b.getClientRects().length && b.getBoundingClientRect().height < 47.5)
  .map(b => (b.getAttribute('data-ws-w') !== null ? 'w' : '') + b.tagName + '«' + (b.textContent || b.placeholder).trim().slice(0, 20) + '» ' + Math.round(b.getBoundingClientRect().height)), scope);

// the page drawn dark: the background of the page and of a word's chip
const dark = page => page.evaluate(() => [document.body, document.querySelector('.ws-w') || document.body].every(e => {
  const m = getComputedStyle(e).backgroundColor.match(/\d+/g).map(Number);
  return m[0] + m[1] + m[2] < 240;
}));
let failure;
try {
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
  const before = await schedules();

  /* ---------------- a: the computer ---------------- */
  console.log('a) the computer, 1280 px, light');
  const desk = await ctxOf('desk', 'light');
  let pg = await open(desk, '/words/it-en/sentences', 'list');
  await pg.waitForSelector('[data-ws-counts]');
  await until(() => pg.locator('[data-ws-counts]').textContent().then(t => /No sentence/.test(t)), 'the empty list', {ms: 8000});
  await shot(pg, 'list-empty-desk-light');
  await pg.click('[data-ws-add]');
  await pg.waitForSelector('[data-ws-src]');
  assert(await pg.locator('[data-ws-translate]').isHidden(), 'no translator here: no "Translate it" button');
  await pg.fill('[data-ws-src]', SRC);
  await pg.fill('[data-ws-dst]', DST);
  await pg.click('[data-ws-read]');
  await pg.waitForSelector('[data-ws-w="1"]');
  const chips = await pg.$$eval('[data-ws-src-row] [data-ws-w]', bs => bs.map(b => [b.firstChild.textContent, b.classList.contains('ws-pack'), b.getAttribute('aria-pressed')]));
  eq(chips.map(c => c[0]), ['Il', 'cane', 'dorme', 'sulla', 'banca', 'del', 'parco'], 'the sentence cut into its words');
  eq(chips.filter(c => c[1]).map(c => c[0]), ['cane', 'banca'], 'the words the pack teaches are marked');
  eq(chips.filter(c => c[2] === 'true').map(c => c[0]), ['cane', 'banca'], 'proposed: ticked where the translation holds the meaning');
  const lines = await pg.$$eval('svg.ws-ties line', ls => ls.length);
  eq(lines, 2, 'the ties drawn as lines between the rows');
  assert(/Counts for 2 words: cane \(dog\), banca \(bench\)/.test(await pg.textContent('[data-ws-sum]')), 'the summary line says what will be saved');
  await pg.click('[data-ws-w="2"]');                    // dorme
  await pg.waitForSelector('[data-ws-panel-wide][data-ws-panel="2"]');
  assert(/does not teach this word/.test(await pg.textContent('[data-ws-panel-wide]')), 'a word the pack does not teach says what ticking it does');
  await pg.fill('[data-ws-panel-wide] [data-ws-other]', 'to sleep');
  await pg.click('[data-ws-t="2"]');                    // sleeps
  await until(() => pg.$$eval('svg.ws-ties line', ls => ls.length === 3), 'the third tie', {ms: 4000});
  await pg.click('[data-ws-w="4"]');                    // banca
  await pg.waitForSelector('[data-ws-panel-wide][data-ws-panel="4"]');
  eq(await pg.$$eval('[data-ws-panel-wide] [data-ws-unit]', ps => new Set(ps.map(p => p.dataset.wsUnit)).size), 2, 'banca: its two units, each its own group of meanings');
  assert(await pg.isChecked('[data-ws-panel-wide] [data-ws-meaning="bench"]'), 'the proposed meaning is chosen');
  await shot(pg, 'add-desk-light');
  await pg.click('[data-ws-save]');
  await pg.waitForURL(/\/sentences\?saved=/);
  await pg.waitForSelector('[data-ws-row]');
  const row1 = await pg.textContent('[data-ws-row]');
  assert(row1.includes(SRC) && row1.includes('cane — dog') && row1.includes('dorme — to sleep') && row1.includes('banca — bench'),
         'the list shows it with its three words: ' + row1);
  await shot(pg, 'list-desk-light');
  eq(await schedules().then(s => Object.keys(s).filter(k => !(k in before))), ['dorme.json'], 'dorme, a word of his own, joins Your words; the pack words get no schedule');

  /* ---------------- b, c: edit; leaving asks; nothing ticked is refused ---------------- */
  console.log('b) edit, c) leaving and refusing');
  await pg.click('[data-ws-edit]');
  await pg.waitForSelector('[data-ws-w="4"].ws-on');
  eq(await pg.inputValue('[data-ws-src]'), SRC, 'Edit… opens the page filled');
  await pg.click('[data-ws-w="4"]');
  await pg.check('[data-ws-panel-wide] [data-ws-meaning="bank"]');
  pg.dialogAnswer = 'dismiss';
  await pg.click('[data-ws-back]');
  eq(pg.dialogs, 1, 'leaving with a change asks once');
  assert(/\/sentences\/[0-9a-f]{8}$/.test(pg.url()), 'and stays when the answer is no');
  await pg.click('[data-ws-save]');
  await pg.waitForURL(/\/sentences\?saved=/);
  await pg.waitForSelector('[data-ws-row]');
  assert((await pg.textContent('[data-ws-row]')).includes('banca — bank'), 'the edit is saved');
  eq((await api('/words/api/own-list?code=it&gloss=en')).count, 1, 'still one sentence, edited in place');
  await pg.goto(B + '/words/it-en/sentences/new');
  await pg.fill('[data-ws-src]', 'Il pane è buono.');
  await pg.fill('[data-ws-dst]', 'The bread is good.');
  await pg.click('[data-ws-read]');
  await pg.waitForSelector('[data-ws-w="1"].ws-on');
  await pg.click('[data-ws-w="1"]');
  await pg.uncheck('[data-ws-panel-wide] [data-ws-tick]');
  await pg.click('[data-ws-save]');
  await until(() => pg.locator('.wd-toast').textContent().then(t => /Tick at least one word/.test(t)).catch(() => false), 'the refusal', {ms: 4000});
  assert(true, 'Save refused with no word ticked, in words');
  pg.dialogAnswer = 'accept';
  await pg.goto(B + '/words/it-en/sentences');
  await pg.close();

  console.log('a) the computer, dark; a narrow window');
  const deskDark = await ctxOf('desk', 'dark');
  pg = await open(deskDark, '/words/it-en/sentences/new', 'add dark');
  await pg.fill('[data-ws-src]', SRC); await pg.fill('[data-ws-dst]', DST);
  await pg.click('[data-ws-read]'); await pg.waitForSelector('[data-ws-w="1"]');
  await pg.click('[data-ws-w="4"]');
  assert(await dark(pg), 'the dark theme');
  await shot(pg, 'add-desk-dark');
  pg.dialogAnswer = 'accept';
  await pg.goto(B + '/words/it-en/sentences'); await pg.waitForSelector('[data-ws-row]');
  await shot(pg, 'list-desk-dark');
  await pg.close();
  const narrowCtx = await ctxOf('narrow', 'light');
  pg = await open(narrowCtx, '/words/it-en/sentences/new', 'narrow');
  eq(await pg.getAttribute('#ws-root', 'data-ws-layout'), 'narrow', 'a window of 820 px takes the narrow layout');
  await pg.close();

  /* ---------------- d: the phone, 390 and 320 ---------------- */
  for (const [kind, theme] of [['phone', 'light'], ['phone', 'dark'], ['small', 'light'], ['small', 'dark']]) {
    const w = kind === 'phone' ? 390 : 320;
    console.log(`d) the phone, ${w} px, ${theme}`);
    const ctx = await ctxOf(kind, theme);
    pg = await open(ctx, '/words/it-en/sentences/new', `phone ${w} ${theme}`);
    pg.dialogAnswer = 'accept';
    eq(await pg.getAttribute('#ws-root', 'data-ws-layout'), 'narrow', `${w} px: the narrow layout`);
    if (theme === 'dark') assert(await dark(pg), `${w} px: drawn dark`);
    await pg.locator('[data-ws-src]').tap(); await pg.fill('[data-ws-src]', 'Il gatto mangia il pane.');
    await pg.fill('[data-ws-dst]', 'The cat eats the bread.');
    await pg.locator('[data-ws-read]').tap();
    await pg.waitForSelector('[data-ws-w="1"]');
    eq(await pg.$$eval('[data-ws-src-row] .ws-on', bs => bs.map(b => b.firstChild.textContent)), ['gatto', 'pane'], `${w} px: gatto and pane proposed`);
    await pg.locator('[data-ws-w="2"]').tap();                       // mangia
    await pg.waitForSelector('[data-ws-word-sheet] [data-ws-panel="2"]');
    const sheetBox = await pg.locator('[data-ws-word-sheet] .wd-sheet').boundingBox();
    assert(sheetBox.x >= 0 && sheetBox.x + sheetBox.width <= w + 1, `${w} px: the word's sheet fits the screen (${Math.round(sheetBox.width)} px)`);
    assert(sheetBox.y + sheetBox.height >= (kind === 'phone' ? 844 : 640) - 2, `${w} px: the sheet comes from the foot`);
    await pg.fill('[data-ws-word-sheet] [data-ws-other]', 'to eat');
    await pg.locator('[data-ws-word-sheet] [data-ws-pt="2"]').tap();   // eats, tapped in the sheet
    await until(() => pg.getAttribute('[data-ws-word-sheet] [data-ws-pt="2"]', 'aria-pressed').then(v => v === 'true'), 'the tie in the sheet', {ms: 4000});
    assert(true, `${w} px: tap then tap ties mangia to "eats" inside the sheet`);
    eq(await small(pg, '[data-ws-word-sheet]'), [], `${w} px: every control of the sheet a finger's height`);
    await shot(pg, `add-phone${w}-${theme}-sheet`, false);
    await pg.locator('[data-ws-word-sheet] [data-ws-pt="2"]').tap();   // untie, then tie again
    eq(await pg.getAttribute('[data-ws-word-sheet] [data-ws-pt="2"]', 'aria-pressed'), 'false', `${w} px: tap again unties`);
    await pg.locator('[data-ws-word-sheet] [data-ws-pt="2"]').tap();
    await pg.locator('[data-ws-done]').tap();
    await pg.waitForSelector('[data-ws-word-sheet]', {state: 'detached'});
    eq(await pg.$$eval('[data-ws-dst-row] [data-ws-t="2"] .ws-num', ns => ns.map(x => x.textContent)), ['2'], `${w} px: the tie a number on the translation's word`);
    eq(await widest(pg), [], `${w} px: nothing wider than the screen`);
    eq(await small(pg, '#ws-root'), [], `${w} px: every control of the page a finger's height`);
    await shot(pg, `add-phone${w}-${theme}`);
    if (kind === 'phone' && theme === 'light') {
      await pg.locator('[data-ws-save]').tap();
      await pg.waitForURL(/\/sentences\?saved=/);
      await pg.waitForSelector('[data-ws-row]');
      eq(await widest(pg), [], `${w} px: the list fits`);
      await shot(pg, `list-phone${w}-${theme}`);
    }
    await ctx.close();
  }

  /* ---------------- d2: the sentence model answers late ---------------- */
  // The sentence model proposes ties for the words that have none.  Its answer is held here until the person has tied
  // "mangia" and untied it again: what they did stands, the model never ties a word they have touched.  (a0.8.8: it
  // did, so the flow above was red in four runs of ten where the model is installed, and nowhere else.)
  console.log('d2) the sentence model\'s answer comes after the person\'s own tap');
  {
    const ctx = await ctxOf('phone', 'light');
    pg = await open(ctx, '/words/it-en/sentences/new', 'late model');
    pg.dialogAnswer = 'accept';
    let letGo, asked = 0;
    const held = new Promise(r => { letGo = r; });
    await pg.route('**/words/api/own-align', async route => {
      asked++;
      await held;
      await route.fulfill({json: {ok: true, available: true, links: [[1, 1], [2, 2], [4, 4]]}});
    });
    await pg.fill('[data-ws-src]', 'Il gatto mangia il pane.');
    await pg.fill('[data-ws-dst]', 'The cat eats the bread.');
    await pg.locator('[data-ws-read]').tap();
    await pg.waitForSelector('[data-ws-w="1"]');
    await until(() => asked === 1, 'the page to ask the sentence model', {ms: 5000});
    const eats = '[data-ws-word-sheet] [data-ws-pt="2"]', pressed = () => pg.getAttribute(eats, 'aria-pressed');
    await pg.locator('[data-ws-w="2"]').tap();
    await pg.waitForSelector(eats);
    await pg.fill('[data-ws-word-sheet] [data-ws-other]', 'to eat');
    await pg.locator(eats).tap();
    await until(async () => await pressed() === 'true', 'the person\'s tie', {ms: 4000});
    await pg.locator(eats).tap();
    await until(async () => await pressed() === 'false', 'the person\'s tie taken off', {ms: 4000});
    const answered = pg.waitForResponse('**/words/api/own-align');
    letGo();
    await (await answered).finished();
    await pg.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));   // the page has drawn it
    eq(await pressed(), 'false', 'mangia, untied by the person, stays untied when the model\'s answer comes');
    await ctx.close();
  }
  {
    // the same answer through the page's other doors: it still ties a word nobody has decided; the words read again;
    // an answer to words that are no longer the page's; a sentence saved with a word untied, opened again
    const ctx = await ctxOf('desk', 'light');
    pg = await open(ctx, '/words/it-en/sentences/new', 'late model, desk');
    pg.dialogAnswer = 'accept';
    const waiting = [];
    await pg.route('**/words/api/own-align', route => new Promise(done => waiting.push(async links => {
      await route.fulfill({json: {ok: true, available: true, links}}); done(); })));
    const answer = async (n, links) => {
      const came = pg.waitForResponse('**/words/api/own-align');
      await waiting[n](links);
      await (await came).finished();
      await pg.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
    };
    const ties = () => pg.evaluate(() => { const s = window.ParsehOwnSentences.edit().state();
      return Object.fromEntries(s.words.map((w, i) => [w.form, ((s.links[i] || {}).ties || []).map(t => s.dst.substr(t[0], t[1])).join(' ')])); });
    const readAgain = async n => { await pg.click('[data-ws-read]'); await until(() => waiting.length === n, `question ${n} to the model`, {ms: 5000}); };
    await pg.fill('[data-ws-src]', 'Il gatto mangia il pane.'); await pg.fill('[data-ws-dst]', 'The cat eats the bread.');
    await readAgain(1);
    await pg.click('[data-ws-w="2"]'); await pg.fill('[data-ws-panel-wide] [data-ws-other]', 'to eat');
    await pg.click('[data-ws-done]');
    await answer(0, [[2, 2]]);
    eq((await ties()).mangia, 'eats', 'a word ticked meanwhile and tied by nobody: the model\'s late answer still ties it');
    await pg.click('[data-ws-w="2"]'); await pg.click('[data-ws-t="2"]');
    eq((await ties()).mangia, '', 'untied by the person');
    await readAgain(2);
    await answer(1, [[2, 2]]);
    eq((await ties()).mangia, '', 'the words read again: still untied when the model answers');
    await readAgain(3);
    await pg.fill('[data-ws-src]', 'Oggi il gatto mangia il pane.');
    await readAgain(4);
    await pg.click('[data-ws-w="3"]'); await pg.fill('[data-ws-panel-wide] [data-ws-other]', 'to eat');
    await answer(2, [[3, 3]]);
    eq((await ties()).mangia, '', 'an answer to the words read before ties nothing in the words read since');
    await pg.click('[data-ws-done]');
    await pg.focus('[data-ws-w="1"]');
    await answer(3, [[3, 2]]);
    eq((await ties()).mangia, 'eats', 'the answer to these words does');
    eq(await pg.evaluate(() => document.activeElement.getAttribute('data-ws-w')), '1', 'and the keyboard stays on the word it was at');
    await pg.click('[data-ws-w="3"]'); await pg.click('[data-ws-t="2"]');
    await pg.click('[data-ws-save]');
    await pg.waitForURL(/\/sentences\?saved=/);
    const id = new URL(pg.url()).searchParams.get('saved');
    await pg.goto(B + '/words/it-en/sentences/' + id);
    await until(() => waiting.length === 5, 'the saved sentence\'s question to the model', {ms: 8000});
    await answer(4, [[3, 2]]);
    eq((await ties()).mangia, '', 'saved untied, opened again: untied still when the model answers');
    await api('/words/api/own-delete', {code: 'it', gloss: 'en', id: +id});
    await ctx.close();
  }
  // the answer comes while a meaning is being typed: the box, the cursor in it and what is typed stay, and the tie shows
  for (const kind of ['desk', 'phone']) {
    const ctx = await ctxOf(kind, 'light');
    pg = await open(ctx, '/words/it-en/sentences/new', 'late model, typing, ' + kind);
    pg.dialogAnswer = 'accept';
    let send, asked = 0;
    await pg.route('**/words/api/own-align', route => { asked++; return new Promise(done => { send = async links => {
      await route.fulfill({json: {ok: true, available: true, links}}); done(); }; }); });
    const answered = async links => {
      const came = pg.waitForResponse('**/words/api/own-align');
      await send(links); await (await came).finished();
      await pg.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
    };
    await pg.fill('[data-ws-src]', 'Il gatto mangia il pane.'); await pg.fill('[data-ws-dst]', 'The cat eats the bread.');
    await pg.click('[data-ws-read]');
    await until(() => asked === 1, 'the page to ask the sentence model', {ms: 5000});
    // "Il" ticked and tied by nobody, for the model to tie; then "mangia" open, its meaning being typed
    const inPanel = kind === 'desk' ? '[data-ws-panel-wide]' : '[data-ws-word-sheet]';
    await pg.click('[data-ws-w="0"]'); await pg.fill(inPanel + ' [data-ws-other]', 'the'); await pg.click('[data-ws-done]');
    await pg.click('[data-ws-w="2"]');
    const box = inPanel + ' [data-ws-other]';
    await pg.click(box);
    await pg.keyboard.type('to et');
    await pg.keyboard.press('ArrowLeft');                      // the cursor before the last letter
    await answered([[0, 0], [2, 2]]);
    const at = await pg.evaluate(() => { const e = document.activeElement;
      return {box: e.matches('[data-ws-other]'), typed: e.value, cursor: e.selectionStart}; });
    eq(at, {box: true, typed: 'to et', cursor: 4}, `${kind}: the answer comes while a meaning is typed: the cursor stays where it was`);
    await pg.keyboard.type('a');
    eq(await pg.inputValue(box), 'to eat', `${kind}: and the typing goes on`);
    eq(await pg.locator('[data-ws-dst-row]:not(.ws-in-panel) [data-ws-t="0"]').evaluate(b => b.classList.contains('ws-tied')), true,
       `${kind}: the model's tie of another word is drawn meanwhile`);
    const eats = kind === 'desk' ? '[data-ws-t="2"]' : '[data-ws-word-sheet] [data-ws-pt="2"]';
    await pg.click(eats);
    eq(await pg.getAttribute(eats, 'aria-pressed'), 'true', `${kind}: the word being decided was left alone, so a tap on "eats" ties it, never unties it`);
    await ctx.close();
  }

  /* ---------------- e: right to left, Japanese ---------------- */
  console.log('e) Persian and Japanese');
  const phone = await ctxOf('phone', 'light');
  pg = await open(phone, '/words/fa-en/sentences/new', 'fa');
  pg.dialogAnswer = 'accept';
  eq(await pg.getAttribute('[data-ws-src]', 'dir'), 'rtl', 'the Persian sentence is typed right to left');
  await pg.fill('[data-ws-src]', 'سگ من نان می کنم.');
  await pg.fill('[data-ws-dst]', 'My dog, I do bread.');
  await pg.locator('[data-ws-read]').tap();
  await pg.waitForSelector('[data-ws-w="1"]');
  const fa = await pg.$$eval('[data-ws-src-row] [data-ws-w]', bs => bs.map(b => b.firstChild.textContent));
  assert(fa.includes('می کنم'), 'the prefix written apart is one word with its verb: ' + JSON.stringify(fa));
  eq(await pg.getAttribute('[data-ws-src-row]', 'dir'), 'rtl', 'the Persian words run right to left');
  await shot(pg, 'add-phone390-fa');
  await pg.goto(B + '/words/ja-en/sentences/new');
  await pg.fill('[data-ws-src]', '犬が好きです。');
  await pg.fill('[data-ws-dst]', 'I like dogs.');
  await pg.locator('[data-ws-read]').tap();
  await pg.waitForSelector('[data-ws-w="0"]');
  const jw = await pg.$$eval('[data-ws-src-row] [data-ws-w]', bs => bs.map(b => [b.firstChild.textContent, b.classList.contains('ws-on')]));
  eq(jw[0], ['犬', true], 'Japanese: 犬 cut out, in the pack, proposed by "dogs"');
  await shot(pg, 'add-phone390-ja');
  await phone.close();

  /* ---------------- f: a pack rebuilt ---------------- */
  console.log('f) a pack rebuilt without banca\'s "bench"');
  // the first sentence again with banca as bench (b changed it to bank)
  const list0 = await api('/words/api/own-list?code=it&gloss=en');
  const first = list0.sentences.find(r => r.src === SRC);
  await api('/words/api/own-save', {code: 'it', gloss: 'en', id: first.id, src: SRC, dst: DST, words: [
    {at: 3, len: 4, meaning: 'dog', ties: [[4, 3]]}, {at: 20, len: 5, meaning: 'bench', ties: [[27, 5]], key: 'banca'}]});
  const rb = await run(PY, ['-c', PACKS, TMP, 'it']);
  if (rb.code) throw Error('the rebuild:\n' + rb.err);
  const desk2 = await ctxOf('desk', 'light');
  pg = await open(desk2, '/words/it-en/sentences', 'look');
  await pg.waitForSelector('[data-ws-look]');
  const firstRow = await pg.textContent('[data-ws-row]');
  assert(firstRow.includes('Needs a look') && firstRow.includes(SRC), '"Needs a look" first, the sentence kept');
  assert(/no longer gives “banca” the meaning “bench”/.test(firstRow), 'it says what changed: ' + firstRow);
  await shot(pg, 'list-look-desk-light');
  await pg.click('[data-ws-row] [data-ws-edit]');
  await pg.waitForSelector('[data-ws-w].ws-look');
  eq(await pg.$$eval('[data-ws-w].ws-look', bs => bs.map(b => b.firstChild.textContent)), ['banca'], 'its chip is drawn dashed on the page');
  await shot(pg, 'edit-look-desk-light');
  await pg.close();

  /* ---------------- g: delete one, delete all ---------------- */
  console.log('g) delete one, delete all');
  pg = await open(desk2, '/words/it-en/sentences', 'delete');
  await pg.waitForSelector('[data-ws-row]');
  const nBefore = (await api('/words/api/own-list?code=it&gloss=en')).count;
  await pg.click('[data-ws-row] [data-ws-delete]');
  await pg.waitForSelector('[data-ws-delete-sheet]');
  await shot(pg, 'delete-one-desk-light', false);
  await pg.click('[data-ws-delete-sheet] [data-ws-where]');
  await until(async () => (await api('/words/api/own-list?code=it&gloss=en')).count === nBefore - 1, 'the deletion', {ms: 6000});
  assert(true, 'Delete asks once, then deletes one sentence');
  await pg.click('[data-ws-delete-all]');
  await pg.waitForSelector('[data-ws-delete-all-sheet]');
  assert((await pg.textContent('[data-ws-delete-all-sheet]')).includes(String(nBefore - 1) + ' sentence'), 'Delete all says how many');
  await shot(pg, 'delete-all-desk-light', false);
  await pg.click('[data-ws-delete-all-sheet] [data-ws-where]');
  await until(async () => (await api('/words/api/own-list?code=it&gloss=en')).count === 0, 'all deleted', {ms: 6000});
  assert(true, 'all deleted');
  const after = await schedules();
  eq(Object.keys(before).filter(k => after[k] !== before[k]), [], 'every schedule there before is as it was');

  /* ---------------- h ---------------- */
  eq(errors, [], 'no page error');
  assert(!/Traceback/.test(srv.log()), 'no traceback in the hub');
  eq((await run(PY, ['-c', OWN])).out, configBefore, "the checkout's config/ as it was");
} catch (e) {
  failure = e;
} finally {
  try { await browser?.close(); } catch (_) {}
  try { await srv.stop(); } catch (e) { failure = failure || e; }
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
if (failure) { console.error(String(failure.message || failure)); if (errors.length) console.error(errors.join('\n')); failed(String(failure.message || failure)); }
done();
