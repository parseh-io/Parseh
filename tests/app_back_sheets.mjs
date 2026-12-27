// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, done, eq, onPage, until } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/app_back_sheets.mjs
//      UIREAD_ROOT=<another tree> runs the same checks against that tree's pages.
//
// THREE FAULTS FOUND IN THE REAL ANDROID APP (a0.8.7), on the server in the app mode (tests/glossjob_harness.py --app):
//  A) the app's Back (ParsehPage.onBack) closes a sheet that pushed a history entry -- the ⚙ sheet by its steps, the
//     dictionary's, "for later" -- and leaves the page only when none is open: after a ✕, at once after a ✕, twice fast,
//     after a reload with the sheet open
//  A2) "Gloss a stretch", of a book and of a video, which pushes no entry: Back closes it, and what is open over it first
//  A3) the reason of a "not sure" mark, glosses beside the chunks, by a tap
//  D) "Gloss a stretch" on a phone: every button of it a finger's and none under the pill or a job's panel, the pill
//     never over the bar, its words a finger's ("tap"); the floating pencil not over a sheet; no text under the clock
//  B) the panel of a job sent to a computer leaves the activity pill clear, and its buttons are a finger's
//  C) "Get a dictionary for this language" in the ⚙ is a link to this device's own page
const ROOT = Deno.env.get('UIREAD_ROOT') || await Deno.realPath(new URL('..', import.meta.url));
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3', KEY = 'glossjob-test-key-0123456789abcdefghij';
const F = ROOT + '/tests/fixtures/', BOOK = '/books/persian/names-fa/reader/';
const S = await startServer({root: ROOT, harness: ROOT + '/tests/glossjob_harness.py', ready: '/__version', args: ['serve', '{tree}', '{port}', '--fake=0', '--app', '--partner'], guard: false,
  build: async tree => { const o = await new Deno.Command(PY, {cwd: ROOT, args: ['tests/glossjob_harness.py', 'build', tree, '--book', F + 'books/persian/names-fa', '--video', F + 'videos/persian/fA6bK2mQ8sT'],
                                                          stdout: 'piped', stderr: 'piped'}).output(); if (!o.success) throw Error(new TextDecoder().decode(o.stderr));
    await Deno.mkdir(tree + '/config', {recursive: true}); await Deno.writeTextFile(tree + '/config/fake-partner.json', JSON.stringify([{name: 'Study computer', can: true, levels: ['dictionary']}])); }});
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN') || undefined}), errors = [];
async function open(path, dark, answers = {}) {
  const ctx = await browser.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, colorScheme: dark ? 'dark' : 'light', serviceWorkers: 'block'});
  await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.abort());
  await ctx.addCookies([{name: 'parseh_app_key', value: KEY, url: S.base}]);
  for (const [u, j] of Object.entries(answers)) await ctx.route(u, r => r.fulfill({json: j}));
  const p = await ctx.newPage(); p.setDefaultTimeout(12000);
  p.on('pageerror', e => errors.push(e.message));
  await p.goto(S.base + '/m/books/'); await p.goto(S.base + path);
  await onPage(p, () => !!(window.ParsehPage && window.Parseh && Parseh.dictSheet && window.ParsehJobs && document.querySelector('.dk-bar-gear')), null, path + ': the page is ready');
  return p;
}
const back = p => p.evaluate(() => ParsehPage.onBack());
const at = p => new URL(p.url()).pathname;
const gear = p => p.locator('.pg-panel').filter({visible: true}).count();
const sheet = p => p.evaluate(() => { Parseh.dictSheet({box: document.createElement('div'), lang: {code: 'fa', dir: 'rtl'}, title: 'x'}); });
const sheets = p => p.locator('.m-dback').count();
const left = (p, what) => until(() => at(p) !== BOOK && !at(p).startsWith('/youtube/v/'), what);
async function part(name, f) { try { await f(); } catch (e) { check(false, name + ' ran to its end: ' + String(e.message).split('\n')[0]); } }

await Promise.all([
  part('A, the ⚙', async () => {
    const p = await open(BOOK, false);
    await p.click('.dk-bar-gear'); await until(async () => await gear(p) === 1, 'the ⚙ sheet is open');
    await p.locator('.pg-panel').getByText(/^Looking a word up$/).filter({visible: true}).first().click();
    await onPage(p, () => /:1$/.test((history.state || {}).parsehGear || ''), null, 'a theme is on stage');
    const link = await p.evaluate(() => { const a = [...document.querySelectorAll('.pg-panel a')].find(x => /Get a dictionary/.test(x.textContent)); return a && [a.getAttribute('href'), a.getClientRects().length > 0]; });
    eq(link, ['/m/settings/reading/', true], 'C: "Get a dictionary for this language" is a link to this device\'s own page');
    await back(p); await onPage(p, () => /:0$/.test((history.state || {}).parsehGear || ''), null, 'Back from a theme: the index');
    check(at(p) === BOOK && await gear(p) === 1, 'and the sheet is still open, on the book');
    await back(p); await until(async () => await gear(p) === 0, 'Back from the index: the sheet is closed');
    eq(at(p), BOOK, 'and the book is still here');
    await back(p); await left(p, 'Back with nothing open: the shelf');
    await p.context().close();
  }),
  part('A, the dictionary', async () => {
    const p = await open(BOOK, true);
    await sheet(p); eq(await sheets(p), 1, 'the dictionary\'s sheet is open');
    await back(p); await until(async () => await sheets(p) === 0, 'Back closes the dictionary\'s sheet'); eq(at(p), BOOK, 'on the book');
    // two at once: the sheet, then the page
    await sheet(p); await p.evaluate(() => { ParsehPage.onBack(); ParsehPage.onBack(); }); await left(p, 'Back pressed twice fast: the sheet, then the shelf');
    await p.context().close();
  }),
  part('A, after a ✕', async () => {
    const p = await open(BOOK, false);
    await sheet(p); await p.keyboard.press('Escape'); await until(async () => await sheets(p) === 0 && !(await p.evaluate(() => history.state)), 'the sheet closed by itself, its entry given back');
    await back(p); await left(p, 'then one Back is the shelf: no stale entry');
    await p.goto(S.base + BOOK); await onPage(p, () => !!(window.ParsehPage && window.Parseh && Parseh.dictSheet && document.querySelector('.dk-bar-gear')), null, 'the book again');
    await sheet(p); await p.evaluate(() => { document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true, cancelable: true})); ParsehPage.onBack(); });
    await left(p, 'Back in the very instant of the ✕: the shelf, once'); eq(at(p), '/m/books/', 'and no further than the shelf');
    await p.context().close();
  }),
  part('A, a reload', async () => {
    const p = await open(BOOK, false);
    await sheet(p); await p.reload(); await onPage(p, () => !!(window.ParsehPage && document.querySelector('.dk-bar-gear')), null, 'reloaded with the sheet open');
    await back(p); await left(p, 'its entry is of before: one Back is the shelf');
    await p.context().close();
  }),
  part('A, the player', async () => {
    const p = await open('/youtube/v/fA6bK2mQ8sT/', true);
    await p.click('.dk-bar-gear'); await until(async () => await gear(p) === 1, 'player: the ⚙ sheet is open');
    await back(p); await until(async () => await gear(p) === 0, 'player: Back closes it');
    check(at(p).startsWith('/youtube/v/'), 'player: on the video');
    // something opened over the sheet, with a handler of its own, goes first
    await sheet(p); await p.evaluate(() => { window.over = 1; ParsehPage.pushBack(() => { window.over = 0; }); });
    await back(p); eq([await p.evaluate(() => window.over), await sheets(p)], [0, 1], 'what was opened over the sheet closes first');
    await back(p); await until(async () => await sheets(p) === 0, 'then the sheet');
    await p.context().close();
  }),
  ...['book', 'video'].map(k => part('A2, ' + k, async () => {
    const p = await open(k === 'book' ? BOOK : '/youtube/v/fA6bK2mQ8sT/', k === 'video'), here = at(p), box = p.locator(k === 'book' ? '#rgbox' : '#rgpanel');
    await onPage(p, () => document.documentElement.classList.contains('m-gloss-own'), null, k + ': a computer can gloss it');
    const press = () => p.evaluate(() => document.getElementById('rgn').click());
    await press(); await box.waitFor();
    await back(p); await box.waitFor({state: 'hidden'}); check(at(p) === here, k + ': Back closes "Gloss a stretch", and the page stays');
    await press(); await box.waitFor(); await sheet(p);
    await back(p); await until(async () => await sheets(p) === 0, k + ': the sheet opened over it closes first'); check(await box.isVisible(), k + ': with the stretch still open under it');
    await box.locator('#rgclose').evaluate(x => x.click()); await box.waitFor({state: 'hidden'});
    await back(p); await until(() => at(p) !== here, k + ': closed by its own button, one Back is the shelf');
    await p.context().close();
  })),
  part('A3', async () => {
    const q = await open(BOOK, true, {'**/__glossdoubt': {ok: true, chunks: {0: {why: ['two dictionaries disagree about the meaning of this word, and the translation has neither of the two meanings']}}, pending: 0, credits: []}});
    const why = q.locator('.row[data-c="0"] .pz-doubtwhy'); await why.waitFor();
    const r = await why.evaluate(b => { b.scrollIntoView({block: 'center'}); const c = b.getBoundingClientRect(), x = c.left + c.width / 2, y = c.top + c.height / 2; const on = d => document.elementFromPoint(x, y + d) === b; return on(-21) && on(21); });
    check(r, 'the "why?" beside a doubtful gloss takes a finger, 44px high');
    const at = () => why.evaluate(b => { const g = b.parentElement.getBoundingClientRect(); return [Math.round(g.left), Math.round(g.right)]; }), was = await at();
    await why.tap(); const line = q.locator('.row[data-c="0"] .pz-doubtline'); await line.waitFor(); eq(await at(), was, 'and the gloss stays where it was, beside its chunk');
    check(/two dictionaries disagree/.test(await line.textContent()), 'and says the reason');
    await q.context().close();
  }),
  ...['book', 'video'].map(k => part('D, ' + k, async () => {
    const p = await open(k === 'book' ? BOOK : '/youtube/v/fA6bK2mQ8sT/', k === 'book'), sel = k === 'book' ? '#rgbox' : '#rgpanel';
    await onPage(p, () => document.documentElement.classList.contains('m-gloss-own'), null, k + ': a computer can gloss it');
    await p.evaluate(() => { document.getElementById('rgn').click(); window.act = Parseh.working('Glossing a stretch of the book'); });
    await p.locator(sel).waitFor();
    const words = await p.locator(sel).innerText();
    check(/\b[Tt]ap\b/.test(words) && !/click/i.test(words), k + ': its words say tap, never click');
    const low = await p.evaluate(s => [...document.querySelectorAll(s + ' button')].filter(b => b.getClientRects().length && b.getBoundingClientRect().height < 44).map(b => b.id || b.className || b.textContent), sel);
    eq(low, [], k + ': every button of it is 44px high');
    const covered = () => p.evaluate(s => { const pill = document.querySelector('#parseh-activity .pa-pill').getBoundingClientRect(), pj = document.querySelector('.pj-panel'), bar = document.querySelector('.dk-bar').getBoundingClientRect(),
        box = document.querySelector(s).getBoundingClientRect(), hit = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
      return {pill: hit(pill, box) && !!document.elementFromPoint((pill.left + pill.right) / 2, (pill.top + pill.bottom) / 2)?.closest('#parseh-activity'), bar: hit(pill, bar), panel: !!pj && hit(pj.getBoundingClientRect(), box), tall: box.height > 200}; }, sel);
    await p.evaluate(() => { ParsehPage.setInsets({top: 30, bottom: 24}); window.dispatchEvent(new Event('resize')); });   // the reader measures its bar at a resize
    const none = {pill: false, bar: false, panel: false, tall: true};
    await until(async () => JSON.stringify(await covered()) === JSON.stringify(none), k + ': the pill is over neither the sheet nor the bar');
    await p.route('**/x-job', r => r.fulfill({status: 409, json: {ok: false, error: 'This device glosses nothing itself.', jobs: {kind: 'gloss', send: [{id: 'p', name: 'Study computer', can: true}]}}}));
    await p.evaluate(() => { ParsehJobs.fetch('/x-job', {method: 'POST', body: '{}'}); }); await p.waitForSelector('.pj-panel');
    await until(async () => JSON.stringify(await covered()) === JSON.stringify(none), k + ': and with a job\'s panel up, neither is');
    if (k === 'book') {
      const dim = on => p.evaluate(async on => { document.body.classList.toggle('barhidden', on); await new Promise(r => setTimeout(r, 400)); const b = document.querySelector('#rgback').getBoundingClientRect(), bar = document.querySelector('body > header').getBoundingClientRect();
        return {top: Math.round(b.top), bar: Math.round(bar.height), over: document.elementFromPoint(innerWidth / 2, 5) === document.querySelector('#rgback')}; }, on);
      const away = await dim(true); check(away.top === 0 && away.over, 'the bar away, the dim behind the sheet reaches the top of the screen');
      const there = await dim(false); check(there.top === there.bar && !there.over, 'the bar there, it starts under it: ' + JSON.stringify(there));
    }
    const over = await p.evaluate(async () => { document.querySelector('#rgclose').click(); const pj = document.querySelector('.pj-panel'), pill = document.querySelector('#parseh-activity');
      await new Promise(r => setTimeout(r, 700)); pj.style.width = '148px'; pj.style.left = '16px'; await new Promise(r => setTimeout(r, 700)); const narrow = pill.getBoundingClientRect().bottom > pj.getBoundingClientRect().top; pj.style.width = '330px'; pj.style.minHeight = '190px'; await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
      return {narrow, grown: pill.getBoundingClientRect().bottom > pj.getBoundingClientRect().top}; });
    eq(over, {narrow: false, grown: false}, k + ': the pill is clear of a narrow panel, and at once of one that grows');
    if (k === 'book') {
      await p.locator('#rgclose').evaluate(x => x.click());
      await p.evaluate(() => { ParsehPage.setInsets({top: 30}); const f = document.getElementById('am-edit-float'); if (f) f.hidden = false; });
      const seen = () => p.evaluate(() => { const f = document.getElementById('am-edit-float'); return !!f && f.getClientRects().length > 0; });
      check(await seen(), 'the floating pencil shows on the page'); await sheet(p); check(!(await seen()), 'and not over the dictionary\'s sheet'); await back(p);
      const strip = () => p.evaluate(() => { const c = getComputedStyle(document.documentElement, '::before'); return c.content === 'none' ? 'none' : [c.position, c.height, c.backgroundColor === getComputedStyle(document.body).backgroundColor].join(' '); });
      await p.evaluate(() => document.body.classList.remove('barhidden')); eq(await strip(), 'none', 'with the bar there, no strip of another colour over it');
      await p.evaluate(() => document.body.classList.add('barhidden')); eq(await strip(), 'fixed 30px true', 'the bar gone, the strip under the clock is the page\'s own colour');
    }
    await p.context().close();
  })),
  ...['book', 'video'].map(k => part('G, ' + k, async () => {
    const p = await open(k === 'book' ? BOOK : '/youtube/v/fA6bK2mQ8sT/', k === 'book'), here = at(p), cloud = p.locator('#cloud'), W = k === 'book' ? '.p1 .w' : '#segs .w';
    const word = async () => { await p.evaluate(s => document.querySelector(s).scrollIntoView({block: 'center'}), W); await p.locator(W).first().tap(); await cloud.waitFor(); };
    await p.locator(W).first().waitFor(); await p.evaluate(b => { if (b && !document.body.classList.contains('hovermode')) document.getElementById('hovermode').click(); }, k === 'book');   // a book's tap opens a cloud in this mode
    await word();
    await back(p); await cloud.waitFor({state: 'hidden'}); check(at(p) === here, k + ': Back closes a phrase\'s cloud, and the page stays');
    await word(); await sheet(p);
    await back(p); await until(async () => await sheets(p) === 0, k + ': a sheet opened over the cloud closes first'); eq(await cloud.isVisible(), true, k + ': and the cloud is still open under it');
    await back(p); await cloud.waitFor({state: 'hidden'}); eq(at(p), here, k + ': then the cloud, on the page still');
    await p.evaluate(() => document.getElementById('rgn').click()); const box = p.locator(k === 'book' ? '#rgbox' : '#rgpanel'); await box.waitFor();
    await p.evaluate(([k, s]) => { const w = document.querySelector(s); if (k === 'book') openCloud(w); else ParsehPlayer.gloss(+w.closest('.seg').dataset.i, 0, w); }, [k, W]); await cloud.waitFor();
    await back(p); await cloud.waitFor({state: 'hidden'}); eq(await box.isVisible(), true, k + ': a cloud over "Gloss a stretch" closes alone');
    await back(p); await box.waitFor({state: 'hidden'});
    await word(); await p.evaluate(() => { if (window.ParsehPlayer) ParsehPlayer.ungloss(); else closeCloud(); }); await cloud.waitFor({state: 'hidden'});
    await back(p); await until(() => at(p) !== here, k + ': the cloud closed by itself, one Back leaves the page'); check(true, k + ': a cloud closed another way costs no Back');
    await p.context().close();
  })),
  part('F', async () => {
    for (const [w, h] of [[390, 844], [820, 1180]]) {
      const p = await open('/youtube/v/fA6bK2mQ8sT/'); await p.setViewportSize({width: w, height: h});
      await onPage(p, () => document.documentElement.classList.contains('m-gloss-own') && !!document.querySelector('.nc-dock'), null, 'F: the player'); await p.evaluate(() => document.getElementById('rgn').click()); await p.locator('#rgpanel').waitFor();
      const top = () => p.evaluate(() => Math.round(document.querySelector('#rgpanel').getBoundingClientRect().top)), was = await top();
      await p.evaluate(() => { window.act = Parseh.working('Glossing'); }); await onPage(p, () => !!document.documentElement.style.getPropertyValue('--pa-room'), null, 'F: the pill is up, and placed');
      eq(await top(), was, `player ${w}: the panel stays where it was when the pill comes, off the captions`); await p.context().close();
    }
  }),
  part('E', async () => {
    const p = await open('/youtube/v/fA6bK2mQ8sT/'); await onPage(p, () => !!document.querySelector('.nc-dock'), null, 'E: the player');
    const r = await p.evaluate(() => { const box = document.querySelector('#vid'), s = document.createElement('div'); s.className = 'm-subs'; s.innerHTML = '<div class="m-subline"><p class="fa">one two three four five six seven eight nine ten</p></div>';
      document.documentElement.classList.add('m-vfullon'); box.appendChild(s); const l = s.firstChild.getBoundingClientRect(), d = [...document.querySelectorAll('.nc-dock button')].filter(b => b.getClientRects().length).map(b => b.getBoundingClientRect());
      return {wide: l.width > innerWidth * .7, clear: d.length > 0 && d.every(b => b.top >= l.bottom || b.left >= l.right || b.right <= l.left)}; });
    eq(r, {wide: true, clear: true}, 'full screen held upright: the caption takes the width, clear of the dock\'s buttons'); await p.context().close();
  }),
  part('B', async () => {
    const p = await open(BOOK, true);
    const json = (r, status, o) => r.fulfill({status, contentType: 'application/json', body: JSON.stringify(o)});
    await p.route('**/x-job', r => /send_to/.test(r.request().postData() || '') ? json(r, 202, {ok: true, lent: true, job: {id: 'j1', state: 'taken'}})
      : json(r, 409, {ok: false, error: 'This device glosses nothing itself.', jobs: {kind: 'gloss', send: [{id: 'p', name: 'Study computer', can: true}]}}));
    await p.route('**/__jobs/state?id=j1', r => json(r, 200, {ok: true, id: 'j1', state: 'taken', say: 'on Study computer: glossing chunks 0 to 14 of the book, 3 of 15 done'}));
    await p.evaluate(() => { window.act = Parseh.working('Glossing'); ParsehJobs.fetch('/x-job', {method: 'POST', body: '{}'}); });
    await p.getByRole('button', {name: 'Send to Study computer'}).tap(); await p.waitForSelector('.pj-panel .pj-say:has-text("glossing chunks")'); await p.waitForSelector('#parseh-activity .pa-pill', {state: 'visible'});
    const look = () => p.evaluate(() => { const a = document.querySelector('.pj-panel').getBoundingClientRect(), b = document.querySelector('#parseh-activity .pa-pill').getBoundingClientRect();
      return {clear: b.bottom <= a.top || b.right <= a.left, inside: b.top >= 0 && a.right <= innerWidth - 8, low: Math.min(...[...document.querySelectorAll('.pj-panel button')].map(x => x.getBoundingClientRect().height))}; });
    await until(async () => (await look()).clear, 'B: while the job runs, the pill is clear of its panel');
    const l = await look(); check(l.inside && l.low >= 44, `B: on the screen, and the panel's buttons are a finger's (${l.low}px)`);
    await p.context().close();
  }),
]);
eq([...new Set(errors)], [], 'no page error');
await browser.close(); await S.stop();
done();
