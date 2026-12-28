// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, done, eq, has, onPage, skipped, until } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/read_ui_review.mjs
//      UIREAD_ROOT=<another tree> runs the same checks against that tree's pages; SHOTS=<dir> keeps pictures.
//
// WHAT THE UI REVIEW OF BOOKS AND VIDEOS MENDED (a0.8.7), each on the real server (tests/glossjob_harness.py):
//  a) the job's sheet, reader and player: nothing to gloss = no button; at "replace N glosses" the other button says
//     it leaves the text; the header keeps its height while a job counts; «names» drawn as the header's buttons
//  b) the names page: a change that cannot be made is said in its row; the question found again after a reload
//     says nothing false
//  c) the review dialog: a number typed chooses its own way; a part can be had, said where none is picked
//  e) the app, a paired computer that can gloss (--partner): "gloss a stretch" a row of the ⚙ and the bar one line; the
//     same stretch never sent twice; the player's panel clear of the captions, upright and sideways
//  f) the ⚙ where only the written entries are there: its words name them, not a dictionary
//  d) with real dictionaries (READUI_DATA, a folder holding dict/; skipped without): the written entries in the
//     reader's and the player's chunk editor and in the app's "Look it up"; the panel over the page's first line
const ROOT = Deno.env.get('UIREAD_ROOT') || await Deno.realPath(new URL('..', import.meta.url));
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3', SHOTS = Deno.env.get('SHOTS') || '';
const DATA = Deno.env.get('READUI_DATA') || Deno.env.get('HOME') + '/.cache/parseh-a087-core';
const KEY = 'glossjob-test-key-0123456789abcdefghij';
const F = ROOT + '/tests/fixtures/';
const td = new TextDecoder();
const build = (book, video, blank) => async tree => {
  const o = await new Deno.Command(PY, {cwd: ROOT, args: ['tests/glossjob_harness.py', 'build', tree, '--book', F + 'books/' + book, '--video', F + 'videos/' + video],
                                        stdout: 'piped', stderr: 'piped'}).output();
  if (!o.success) throw Error(td.decode(o.stderr));
  if (blank) {
    const f = tree + '/root/youtube/videos/' + video + '/annotations.json', a = JSON.parse(await Deno.readTextFile(f));
    for (const s of a.segments) for (const c of s.chunks || []) Object.assign(c, {voc: '', tr: '', en: ''});
    await Deno.writeTextFile(f, JSON.stringify(a));
  }
};
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN') || undefined});
const errors = [];
async function open(base, path, {w = 1280, h, dark = false, app = false} = {}) {
  const ctx = await browser.newContext({viewport: {width: w, height: h || (w < 600 ? 844 : 900)}, colorScheme: dark ? 'dark' : 'light', serviceWorkers: 'block',
                                        ...(w < 600 ? {isMobile: true, hasTouch: true} : {})});
  await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.abort());
  if (app) await ctx.addCookies([{name: 'parseh_app_key', value: KEY, url: base}]);
  await ctx.addInitScript(t => { try { localStorage.setItem('parseh_theme', t); localStorage.setItem('yt_dict', '1'); } catch (_e) { /* */ } }, dark ? 'dark' : 'light');
  const p = await ctx.newPage();
  p.setDefaultTimeout(15000);
  p.on('pageerror', e => errors.push(e.message));
  await p.addLocatorHandler(p.locator('.pf-bar .pf-stay'), async l => { await l.click(); });
  await p.goto(base + path);
  return p;
}
const shot = async (p, n) => { if (SHOTS) await p.screenshot({path: `${SHOTS}/${n}.png`}); };
const label = (p, s) => p.locator(s).innerText();
const headH = p => p.evaluate(() => document.querySelector('header').offsetHeight);
async function part(name, f) { try { await f(); } catch (e) { check(false, name + ' ran to its end: ' + String(e.message).split('\n')[0]); } }

const S = await startServer({root: ROOT, harness: ROOT + '/tests/glossjob_harness.py', build: build('persian/names-fa', 'persian/fA6bK2mQ8sT'), ready: '/__version',
                             args: ['serve', '{tree}', '{port}', '--fake=0.8'], guard: false});
const BOOK = '/books/persian/names-fa', NAMES = '/names/book/persian/names-fa/';
async function jobPart(kind) {
  const p = await open(S.base, kind === 'book' ? BOOK + '/reader/' : '/youtube/v/fA6bK2mQ8sT/', {dark: kind === 'video'});
  await p.waitForSelector('#nmdoor');
  const like = await p.evaluate(() => { const g = e => { const c = getComputedStyle(e); return [c.color, c.backgroundColor, c.borderTopWidth, c.fontSize, c.textDecorationLine].join(' '); };
    return [g(document.querySelector('#nmdoor')), g(document.querySelector('#rgn'))]; });
  eq(like[0], like[1], `${kind}: «names» is drawn as the button beside it`);
  const h0 = await headH(p);
  eq(await p.evaluate(() => { const d = document.querySelector('#nmdoor'), h = document.querySelector('header'); d.style.display = 'none'; const v = h.offsetHeight; d.style.display = ''; return v; }), h0,
     `${kind}: at 1280 «names» costs the header no row`);
  await p.click('#rgn'); await p.click('#rgwayown');
  if (kind === 'book') await p.locator('#rgbox .oltree > li.ol-ch > .olr').first().click();
  else { const s = p.locator('#segs .seg'); await s.nth(2).click({position: {x: 5, y: 5}}); await s.nth(4).click({position: {x: 5, y: 5}}); }
  // everything glossed first, so that nothing is left to do
  await until(async () => /Nothing|less than|about/i.test(await p.textContent('#rgownest')), kind + ': the estimate is said');
  if (!/^Nothing/.test(await p.textContent('#rgownest'))) {
    await p.click('#rgowngo'); await p.waitForSelector('#rgownstop:not([hidden])');
    eq(await headH(p), h0, `${kind}: the header keeps its height while the job counts`);
    await p.waitForSelector('#rgownstop', {state: 'hidden', timeout: 60000});
    has(await label(p, '#rgownline'), 'Done on this computer — ', `${kind}: done is said, and where`);
    check(!/last stretch/.test(await label(p, '#rgownline')), `${kind}: and not as the book's last stretch`);
    await until(async () => /^Nothing/.test(await p.textContent('#rgownest')), kind + ': what is left is said once the job is done', {ms: 8000});
  }
  check(await p.isDisabled('#rgowngo'), `${kind}: "Nothing in this stretch needs glossing" leaves no button to press`);
  await p.check('#rgregloss');
  await until(async () => /less than|about/i.test(await p.textContent('#rgownest')) && !(await p.isDisabled('#rgowngo')), kind + ': re-gloss ticked, the button is back');
  await p.click('#rgowngo');
  await p.waitForSelector('#rgownconfirm:not([hidden])', {timeout: 60000});
  eq(await label(p, '#rgownclose'), 'keep the old glosses', `${kind}: beside "replace N glosses", what the other button does`);
  await shot(p, 'job-' + kind);
  await p.click('#rgownclose'); await p.waitForSelector('#rgownconfirm', {state: 'hidden'});
  // the review dialog
  if (kind === 'book') {
    await p.reload(); await p.waitForSelector('#nmdoor'); await p.click('#rgn'); await p.click('#rgreview');
    await p.waitForSelector('#pr-kcount');
    has(await label(p, '.pr-box'), 'pick the stretch first', 'review: nothing picked, how a part is had is said');
    await p.fill('.pr-box input[aria-label="number of passages"]', '3'); await p.keyboard.press('Tab');
    check(await p.isChecked('#pr-kcount'), 'review: a number of passages typed is the way chosen');
    eq(await p.inputValue('.pr-box input[aria-label="number of passages"]'), '3', 'review: and the number is kept');
  }
  await p.context().close();
}
async function namesPart() {
  const p = await open(S.base, NAMES);
  await p.fill('#nm-add-name', 'سارا'); await p.click('#nm-add button[type=submit]');
  await p.click('#nm-again'); await p.click('#nm-start');
  await p.waitForSelector('#nm-confirm', {timeout: 60000});
  await p.reload(); await p.waitForSelector('#nm-confirm');
  check(!/No glossed passage/.test(await label(p, '#nm-notice')), 'names: the question found after a reload says nothing false: ' + (await label(p, '#nm-notice')).split('\n')[0]);
  await p.click('#nm-close'); await p.waitForSelector('#nm-confirm', {state: 'hidden'});
  await p.context().setOffline(true); await p.click('.nm-off');
  check(await p.waitForSelector('.nm-row .nm-pressbad', {timeout: 5000}).then(() => true, () => false), 'names: "Not a name" that could not be saved is said in its row');
  await shot(p, 'names-offline');
  await p.context().setOffline(false); await p.click('.nm-off');
  await onPage(p, () => !!document.querySelector('#nm-offlist'), null, 'names: the same press then takes it off');
  check(await p.locator('.nm-pressbad').count() === 0, 'names: and the message is gone');
  await p.context().close();
}
// one after another where they share the tree: a book has one job
await Promise.all([part('the book', () => jobPart('book').then(() => part('the names page', namesPart))), part('the video', () => jobPart('video'))]);
await S.stop();

// e) a device that sends the job
const P = await startServer({root: ROOT, harness: ROOT + '/tests/glossjob_harness.py', ready: '/__version', args: ['serve', '{tree}', '{port}', '--fake=0.4', '--app', '--partner'], guard: false,
  build: async t => { await build('persian/names-fa', 'persian/fA6bK2mQ8sT')(t); await Deno.mkdir(t + '/config', {recursive: true});
                      await Deno.writeTextFile(t + '/config/fake-partner.json', JSON.stringify([{name: 'Study computer', can: true, levels: ['dictionary']}])); }});
async function appJob(kind, w, h) {
  const p = await open(P.base, kind === 'book' ? BOOK + '/reader/' : '/youtube/v/fA6bK2mQ8sT/', {w, h, app: true, dark: w < 600});
  const t = `app ${w} ${kind}`;
  await onPage(p, () => document.documentElement.classList.contains('m-gloss-own') && document.querySelector('.dk-bar-gear'), null, t + ': a computer of the person\'s can gloss it');
  check(await headH(p) <= 61, `${t}: the header is one line (${await headH(p)})`);
  await p.click('.dk-bar-gear');
  const row = p.getByRole('button', {name: 'Gloss a stretch', exact: true}).filter({visible: true}).first(), theme = p.getByText(/^(Levels|Watching) & reading$/).filter({visible: true}).first();
  await theme.waitFor();
  if (!(await row.isVisible())) await theme.click();
  await row.click();
  if (kind === 'book') await p.locator('#rgbox .oltree > li.ol-ch > .olr').first().click();
  else {
    await p.waitForSelector('#rgpanel:not([hidden])');
    // the page at its end, the last caption is clear of the panel: beside it, or above it
    const clear = async () => { await p.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight)); return await p.evaluate(() => {
      const r = document.querySelector('#rgpanel').getBoundingClientRect(), b = [...document.querySelectorAll('#segs .seg')].pop().getBoundingClientRect();
      return b.left >= r.right || b.bottom <= r.top; }); };
    check(await until(clear, t + ': the last caption clear of the panel').then(() => true, () => false), `${t}: no caption has to stay under the panel`);
    await p.evaluate(() => window.scrollTo(0, 0));
    const s = p.locator('#segs .seg'); await s.nth(0).click({position: {x: 5, y: 5}}); await s.nth(1).click({position: {x: 5, y: 5}});
    check(await p.evaluate(() => { const e = document.querySelector('#rgto'); return e.scrollWidth <= e.clientWidth; }), t + ': the caption picked is said whole');
  }
  if (kind === 'book') eq(await label(p, '#rgowngoname'), await label(p, '#rgowngo'), t + ': its help names the button by its name here');
  // the computer is chosen above the button, and the button names it (a0.8.8): the press sends, with no second question
  await until(async () => /study computer/i.test(await p.innerText('#rgownwhere')), t + ': the computer it goes to is said above the button');
  eq(await label(p, '#rgowngo'), 'gloss on Study computer', t + ': the button names the computer');
  await p.click('#rgowngo');
  await until(async () => /^Sent/.test(await p.textContent('#rgownline')), t + ': sent, and said');
  if (w < 600) { await p.click('#rgowngo'); await until(async () => /^Sent/.test(await p.textContent('#rgownline')), t + ': pressed again');  }
  await shot(p, `app-${w}-${kind}`);
  await p.context().close();
}
// f) the ⚙ of a book whose language has the written entries and no dictionary: it says so, and never "the dictionary"
async function writtenOnly() {
  const p = await open(P.base, BOOK + '/reader/', {w: 390, app: true});
  await p.route('**/__lookup', r => r.fulfill({json: {ok: true, help: true, available: false, corpus_available: false}}));
  await p.reload(); await onPage(p, () => !document.querySelector('#dictmode').hidden && !!document.querySelector('.dk-bar-gear'), null, 'written only: the switch is there');
  const said = async () => { const e = await p.locator('.pg-panel').textContent(); return [/written entries off/.test(e), /no dictionary(?! is installed)/.test(e)]; };
  await p.evaluate(() => { if (DICT.on) document.querySelector('#dictmode').click(); });
  await p.click('.dk-bar-gear'); await onPage(p, () => !!document.querySelector('.pg-panel [data-pg-row=dictmode]'), null, 'written only: the gear');
  eq(await said(), [true, false], 'written only, off: the summary says the written entries are off, not "no dictionary"');
  const help = await p.evaluate(() => document.querySelector('.pg-panel [data-pg-row=dictmode]').textContent);
  has(help, 'the written entries (AI model) for this language. No dictionary is installed for it.', 'written only: the switch says what it looks in');
  check(!help.includes('the dictionary installed for this language'), 'and never "the dictionary installed for this language"');
  await p.evaluate(() => { DICT.words = true; showHelp(); document.querySelector('#dictmode').click(); document.querySelector('#dictmode').click(); });
  await onPage(p, () => /in the dictionary installed for this language\./.test(document.querySelector('.pg-panel [data-pg-row=dictmode]').textContent), null, 'with a dictionary, its words are as they were');
  await p.context().close();
}
await Promise.all([part('the written entries alone', writtenOnly), part('the book in the app', async () => { await appJob('book', 390); await appJob('book', 844, 390); }),
                   part('the video in the app', async () => { await appJob('video', 390); for (const [w, h] of [[844, 390], [820, 1180], [1180, 820]]) await appJob('video', w, h); })]);
{
  const all = Object.values(JSON.parse(await Deno.readTextFile(P.tree + '/config/sync/jobs.json').catch(() => '{"asked":{}}')).asked).map(j => `${j.unit} ${j.args.first}-${j.args.last}`).sort();
  check(all.length === 2 && all[0] !== all[1], 'the app: the same stretch pressed again, and from another size, is one job each: ' + all.join(', '));
}
await P.stop();

let dict = false;
try { dict = [...Deno.readDirSync(DATA + '/dict')].some(f => f.name === 'hi.db'); } catch (_e) { /* none */ }
if (!dict) skipped('the written entries and the panel over the first line', 'no hi.db in ' + DATA + '/dict (READUI_DATA)');
else {
  // two trees: the computer's and a device's
  const up = app => startServer({root: ROOT, harness: ROOT + '/tests/glossjob_harness.py', build: build('hindi/mini-hi', 'hindi/hI2nD4iY6uT', true), ready: '/__version', guard: false,
                                 args: ['serve', '{tree}', '{port}', '--data', DATA, '--dict-only', ...(app ? ['--app'] : [])]});
  const [C, A] = await Promise.all([up(false), up(true)]);
  const HI = '/books/hindi/mini-hi/reader/';
  // a chunk of the book with written entries, asked of the server
  const chunk = async p => { await p.waitForFunction(() => typeof DICT === 'object' && DICT.ready); return await p.evaluate(async () => {
    for (const e of document.querySelectorAll('.p1 [data-c]')) { const n = +e.dataset.c; if (!(SRC[n] || [])[1]) continue;
      const j = await (await fetch('__lookup', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({text: SRC[n][1], sentence: chunkCtx(n).sentence || ''})})).json();
      if ((j.written_rows || []).some(r => (r.written || []).length)) return n; }
    return -1; }); };
  const one = '[data-written] [data-written-id]';
  await Promise.all([
    part('the reader', async () => {
      const p = await open(C.base, HI), n = await chunk(p);
      check(n >= 0, `the book: a chunk with written entries (${n})`);
      await p.evaluate(n => openChunk(n, document.querySelector(`.p1 [data-c="${n}"]`)), n);
      if (!(await p.isVisible('#chside'))) await p.click('#chsrc');
      check(await p.waitForSelector('#chside ' + one, {timeout: 8000}).then(() => true, () => false), "the reader's chunk editor: the written entries among its sources");
      check(await p.locator('#chside [data-written-credit]').count() === 1, 'and their credit, once');
      await shot(p, 'editor-book'); await p.context().close();
      // the panel over the page's first line, its answer longer than the room above
      const q = await open(C.base, HI); await q.waitForFunction(() => typeof DICT === 'object' && DICT.ready);
      await q.evaluate(n => { for (const f of ['kana', 'tr', 'voc', 'en']) { const e = document.querySelector(`.row[data-c="${n}"] .gl .${f}`); if (e) e.remove(); }
        setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); }, n);
      await q.locator(`.p1 [data-c="${n}"]`).first().hover();
      await q.waitForSelector('#cloud ' + one);
      const box = await until(async () => { const b = await q.evaluate(() => { const e = document.querySelector('#cloud .dict'), r = document.querySelector('#cloud').getBoundingClientRect();
        return {h: e.clientHeight, all: e.scrollHeight, top: r.top, foot: r.bottom, win: innerHeight}; }); return b.h ? b : null; }, 'the panel is measured');
      check(box.h >= Math.min(box.all, 350) && box.foot <= box.win && box.top >= 0, 'the panel over the first line has the room under it: ' + JSON.stringify(box));
      await shot(q, 'panel-first-line'); await q.context().close();
    }),
    part('the player', async () => {
      const p = await open(C.base, '/youtube/v/hI2nD4iY6uT/'); await p.waitForSelector('#segs .seg .w[data-j]');
      const at = await p.evaluate(async () => { for (const w of document.querySelectorAll('#segs .seg .w[data-j]')) { const text = (w.querySelector('.fa') || w).textContent.trim(); if (!text) continue;
        const j = await (await fetch('/youtube/api/lookup', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({video: 'hI2nD4iY6uT', text, register: 'spoken'})})).json();
        if ((j.written_rows || []).some(r => (r.written || []).length)) return [w.closest('.seg').dataset.i, w.dataset.j]; } return null; });
      check(!!at, `the video: a phrase with written entries (${at})`);
      const x = p.locator(`#segs .seg[data-i="${at[0]}"] .w[data-j="${at[1]}"]`); await x.scrollIntoViewIfNeeded(); await x.hover(); await p.click('#cloud .mkedit');
      if (!(await p.locator('#cloud .eside:visible').count())) await p.locator('#cloud button', {hasText: '⊕'}).first().click();
      check(await p.waitForSelector('#cloud .eside ' + one, {timeout: 8000}).then(() => true, () => false), "the player's editor: the written entries among its sources");
      await shot(p, 'editor-video'); await p.context().close();
    }),
    part('the app', async () => {
      const p = await open(A.base, HI, {w: 390, app: true}), n = await chunk(p);
      await p.waitForFunction(() => window.ParsehAppMedia || document.querySelector('.am-pencil'));
      await p.locator('.am-pencil:visible, [aria-label*="dit"]:visible').first().tap();
      await p.locator(`.row[data-c="${n}"] .fa`).first().tap(); await p.locator('button:visible').filter({hasText: '✎'}).last().tap();
      await p.locator('button:visible', {hasText: /^More/}).first().tap(); await p.locator('.am-lookbtn').tap();
      check(await p.waitForSelector('.am-lookup ' + one, {timeout: 8000}).then(() => true, () => false), 'the app\'s "Look it up": the written entries');
      await p.locator('.am-lookup [data-written]').scrollIntoViewIfNeeded({timeout: 2000}).catch(() => {});
      const lic = await p.evaluate(() => { const a = document.querySelector('.am-lookup [data-written-credit] a'); if (!a) return null; a.scrollIntoView({block: 'center'}); const r = a.getBoundingClientRect(), x = r.left + r.width / 2;
        const at = y => document.elementFromPoint(x, y) === a; return {up: at(r.top - 13), down: at(r.bottom + 13), like: getComputedStyle(a).color === getComputedStyle(a.parentNode).color}; });
      eq(lic, {up: true, down: true, like: true}, 'the note\'s Licences link: 44px of it takes a finger, in the note\'s own colour');
      await shot(p, 'app-lookup'); await p.context().close();
    }),
  ]);
  await Promise.all([C.stop(), A.stop()]);
}
eq([...new Set(errors)], [], 'no page error');
await browser.close();
done();
