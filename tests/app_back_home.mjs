// SPDX-License-Identifier: GPL-3.0-or-later
/* BACK IS UP, HOME IS THERE, AND NEITHER WAITS (a0.7.3; the owner's 2026-12-01: an add-exercises page reached by a
   back that "worked like the back in a browser", stuck for minutes; "the go back home buttons should be obvious and
   most importantly work immediately and solve any problem of the software that got stuck on something").

     deno run --allow-all tests/app_back_home.mjs        (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)

   Through the launcher's harness (tests/lib/applaunch.mjs), the seeded tree, headless, BY TOUCH:
     A. the app's back key (ParsehPage.onBack(), what the shell calls) on every app page goes to that page's PARENT
        (docs/app-ui.md "Back is up: the tree of parents"), and answers false on the hub only;
     B. the owner's case: the videos' add, then the exercises' add, then back -> the exercises, NOT the videos' add;
     C. ⌂ is in the bar of every page that is not a shelf, 48 px, saying what it is, and takes the page to the hub;
     D. a STUCK page is left at once: the decks', the documents' and the videos' add flows with the server's answers
        held for 60 s (the draft's writes too: the server takes them, its answer never comes) -- ←, ⌂ and ⋯ → Back to
        the shelf each reach their page within 1 s, on the phone and the tablet, upright and sideways;
     E. nothing typed is lost by leaving at once: a field typed and ← tapped before the draft's own write, the server's
        answers held -- the add opened again has it;
   and last the suite's own check: with the old way out (the draft's answer awaited before leaving, served through
   page.route) case D must fail. */
import { startDevice } from './lib/applaunch.mjs';
import { until, onPage, still, check, done, sleep } from './lib/check.mjs';

// the suite's soft check, its name first as it always was: the toolbox's check (a failure counted, the suite goes on)
const expect = (name, ok, detail = '') => { check(!!ok, name, detail && !ok ? String(detail) : undefined); return !!ok; };
const LIMIT = 1000;                          // a way out reaches its page's first byte within 1 s (the owner's "immediately")

const dev = await startDevice({form: 'phone', headless: true, tree: 'seeded', limits: true});
const p = dev.page;
const S = dev.seeded;
const path = () => new URL(p.url()).pathname;

async function open(u) {
  await p.goto(dev.base + u, {timeout: 60000, waitUntil: 'load'});
  await onPage(p, () => !!window.ParsehPage && !!window.Devkit, null, u + ': the page and its kit', {ms: 20000});
  // the page drawn and its back order set up: its back handlers, its height and its elements standing
  await p.evaluate(() => document.fonts && document.fonts.ready.then(() => true));
  await still(() => p.evaluate(() => [window.ParsehPage.backs ? window.ParsehPage.backs() : 0, document.documentElement.scrollHeight,
                                      document.getElementsByTagName('*').length]), u + ': the page drawn', {quiet: 300, ms: 20000});
}
// what the kit's sheets are doing: none in the middle of a slide or a fade (getAnimations), the sheet sought in
const sheetIn = (label, what) => onPage(p, l => [...document.querySelectorAll('.dk-sheet.dk-in button')].some(b => b.textContent.includes(l) && b.getClientRects().length) &&
  !document.getAnimations().some(a => a.playState === 'running' && a.effect && a.effect.target && a.effect.target.closest && a.effect.target.closest('.dk-sheet')),
  label, what, {ms: 10000});
async function rect(sel) {
  return await p.evaluate(s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length);
    if (!e) return null; const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; }, sel);
}
async function tap(sel) {
  const r = await rect(sel);
  if (!r || !r.w) throw Error('nothing to tap: ' + sel + ' on ' + p.url());
  await p.touchscreen.tap(r.x + r.w / 2, r.y + r.h / 2);
}
/* the time from `act` to the new page committed (its first byte in), and where it went */
async function timed(act, want) {
  const from = p.url();
  const t0 = Date.now();
  // a page that must stay (the hub's back) is one that has not moved in 15 s: here the timeout is an answer
  const went = p.waitForURL(u => u.href !== from, {waitUntil: 'commit', timeout: 15000}).then(() => true, () => false);
  const r = await act();
  const moved = await went;
  return {ms: Date.now() - t0, moved, to: moved ? path() : null, search: moved ? new URL(p.url()).search : null, answer: r, want};
}

/* the server's answers held: the request goes to the server (it does its work), its answer is kept back 60 s */
let holding = 0, reaching = 0;
const hold = async route => {
  holding++;
  // `reaching`: the held requests not yet answered BY THE SERVER (it has done its work once route.fetch answers)
  reaching++;
  let resp = null;
  try { resp = await route.fetch({timeout: 120000}); } catch (_) {}
  reaching--;
  await sleep(60000);   // the thing held: the server's answer kept back 60 s from the page (a computer that answers late)
  try { if (resp) await route.fulfill({response: resp}); else await route.abort(); } catch (_) {}
};
/* every add's draft thrown away, straight to the server (not through the page's held routes) */
const ADDS = ['add:deck', 'add:doc', 'add:video', 'add:book', 'addup:deck', 'addup:doc', 'addup:video', 'addup:book'];
const addDrafts = async () => {
  const j = await fetch(dev.base + '/__drafts', {headers: {Cookie: 'parseh_app_key=' + dev.key}}).then(r => r.json(), () => ({}));
  return (j.drafts || []).map(d => d.key).filter(k => ADDS.includes(k)).sort();
};
async function fresh() {
  // the last case's way out sent its draft with keepalive, through the held route: thrown away once the server has it
  // (no held request still on its way to the server), and again if one came in after
  await until(() => reaching === 0, 'the held requests reaching the server', {ms: 30000, every: 50});
  for (let round = 0; ; round++) {
    for (const k of ADDS)
      await fetch(dev.base + '/__drafts/' + encodeURIComponent(k),
                  {method: 'DELETE', headers: {Cookie: 'parseh_app_key=' + dev.key}}).then(r => r.body && r.body.cancel(), () => {});
    const left = await still(async () => [reaching, await addDrafts()], 'no draft of an add coming in', {quiet: 300, ms: 15000});
    if (!left[1].length && !left[0]) break;
    if (round > 5) throw Error('the adds\' drafts keep coming back: ' + JSON.stringify(left));
  }
}
async function holdAll(globs) { for (const g of globs) await p.route(g, hold); }
async function letGo(globs) { for (const g of globs) await p.unroute(g, hold).catch(() => {}); }

/* ---------------- A. the back key on every page */
console.log('A. the back key goes to the parent');
const EN = S.decks.en, [, docEn] = S.docs;
const deck = `/exercises/deck/${EN.folder}/${EN.slug}/`;
const PAGES = [
  ['the hub', '/', null],
  ['the books', '/m/books/', '/'],
  ['the videos', '/m/videos/', '/'],
  ['the exercises', '/exercises/', '/'],
  ['the documents', '/studio/', '/'],
  ['Settings', '/m/settings/', '/'],
  ['Review later', '/later/', '/'],
  /* the Words door (a0.8.0): its list of every language (?all) goes up to the hub.  A pair's parent is that list
     since a0.8.5 (10b9eab6, the UI review H2, lib/appbar.js wordpair): ← up one step to /words/?all -- /words/ alone
     would send the chosen language straight back to the pair.  Studying's parent is its pair */
  ['the words door', '/words/?all', '/'],
  ['a pair of words', '/words/it-en/', '/words/?all'],
  ['studying words', '/words/it-en/study', '/words/it-en/'],
  ['add a book', '/m/books/add/', '/m/books/'],
  ['add a video', '/m/videos/add/', '/m/videos/'],
  ['add a document', '/m/docs/add/', '/studio/'],
  ['add exercises', '/m/decks/add/', '/exercises/'],
  ['a deck', deck, '/exercises/'],
  ['studying', deck + 'study', deck],
  ['a document', `/studio/doc/${docEn.id}`, '/studio/'],
  ['the editor', `/studio/doc/${docEn.id}/edit`, `/studio/doc/${docEn.id}`],
  ['the prompt page', '/studio/prompt', '/studio/'],
  ['a reader', S.readers.en, '/m/books/'],
  ['the player', `/youtube/v/${S.video}/`, '/m/videos/'],
  ['Not on this device', S.unbuilt + '/', '/'],
];
const norm = u => u.replace(/\/index\.html$/, '/');
for (const [name, at, parent] of PAGES) {
  await open(at);
  const r = await timed(() => p.evaluate(() => window.ParsehPage.onBack()), parent);
  if (parent === null) {
    expect(`${name}: back answers false (the app goes to the background), the page stays`, r.answer === false && !r.moved,
          JSON.stringify(r));
  } else {
    // a parent with a query (the Words door's ?all) is reached only with it: the path alone would be another page
    const got = r.to === null ? null : norm(r.to) + (parent.includes('?') ? r.search : '');
    expect(`${name}: back goes to its parent ${parent}`, r.answer === true && r.moved && got === norm(parent),
          JSON.stringify(r));
    expect(`${name}: within ${LIMIT} ms`, r.ms <= LIMIT, r.ms + ' ms');
  }
}
// a section of Settings on a phone: the section closes first (the registry), then the page goes up
await open('/m/settings/reading/');
await onPage(p, () => window.__appSettings && window.__appSettings.ready, null, 'Settings ready', {ms: 10000});
const first = await timed(() => p.evaluate(() => window.ParsehPage.onBack()), '/m/settings/');
const listShown = await p.evaluate(() => !!document.querySelector('#as-panes [data-pane=a].dk-shown'));
expect('a Settings section: the first back closes the section, the page stays', first.answer === true && listShown &&
      /^\/m\/settings\//.test(path()), JSON.stringify({first, listShown, at: path()}));
const second = await timed(() => p.evaluate(() => window.ParsehPage.onBack()), '/');
expect('a Settings section: the second back goes to the hub', second.moved && second.to === '/', JSON.stringify(second));

/* ---------------- B. the owner's case: back is not history */
console.log('B. back after one add and then another');
await open('/');
await open('/m/videos/add/');
await open('/m/decks/add/');
const b = await timed(() => p.evaluate(() => window.ParsehPage.onBack()), '/exercises/');
expect('from the exercises\' add, reached after the videos\' add, back goes to the exercises (not to the videos\' add)',
      b.moved && b.to === '/exercises/', JSON.stringify(b));
await open('/m/videos/add/');
await open('/m/decks/add/');
const bb = await timed(() => tap('.af-back'), '/exercises/');
expect('... and its ← too', bb.moved && bb.to === '/exercises/', JSON.stringify(bb));

/* ---------------- C. ⌂ on every page that is not a shelf */
console.log('C. ⌂ on every page that is not a shelf');
// the pages whose ← goes to the hub (or that are it): ⌂ there would say the same twice.  A pair of words is not one
// since a0.8.5 (10b9eab6, H2): its ← goes up to the door's list, so ⌂ stands beside it as on every page under a pair
const SHELVES = new Set(['/', '/m/books/', '/m/videos/', '/exercises/', '/studio/', '/m/settings/', '/later/', '/words/?all', S.unbuilt + '/']);
for (const [name, at] of PAGES) {
  await open(at);
  const h = await p.evaluate(() => {
    const e = document.querySelector('.dk-bar [data-dk-bar-item=home]');
    if (!e || !e.getClientRects().length) return null;
    const r = e.getBoundingClientRect(), at = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return {w: r.width, h: r.height, label: e.getAttribute('aria-label') || '', title: e.title || '', href: e.getAttribute('href'),
            onTop: !!at && (at === e || e.contains(at))};
  });
  if (SHELVES.has(at)) { expect(`${name}: no ⌂ (its ← is the way home, or it is home)`, h === null, JSON.stringify(h)); continue; }
  expect(`${name}: ⌂ in the bar, 48 px, says it is home, nothing over it`,
        h && h.w >= 48 && h.h >= 48 && /home/i.test(h.label) && /hub/i.test(h.title) && h.href === '/' && h.onTop, JSON.stringify(h));
}
await open(deck);
const hm = await timed(() => tap('.dk-bar [data-dk-bar-item=home]'), '/');
expect('⌂ on a deck goes to the hub within ' + LIMIT + ' ms', hm.moved && hm.to === '/' && hm.ms <= LIMIT, JSON.stringify(hm));

/* ---------------- D. a stuck page is left at once, in four forms */
console.log('D. a page waiting on the server is left at once');
const STUCK = ['**/__drafts/**', '**/studio/api/docs**', '**/__add/languages**', '**/exercises/api/decks**', '**/__add/look/**'];
const FLOWS = [
  {name: 'add exercises (a document\'s, the list held)', at: '/m/decks/add/', shelf: '/exercises/',
   into: async () => {
     if (!(await rect('.af-way[data-v=doc]'))) {
       const step = await p.evaluate(() => (document.querySelector('#flow > [data-step].dk-current') || {}).id);
       const d = await fetch(dev.base + '/__drafts/' + encodeURIComponent('add:deck'), {headers: {Cookie: 'parseh_app_key=' + dev.key}}).then(r => r.text());
       throw Error('the decks\' add did not open at its start: step ' + step + ', the server\'s draft ' + d.slice(0, 300));
     }
     await tap('.af-way[data-v=doc]');
     // chosen, and the flow gone on to its next step (lib/addflow.js tiles, goOn), standing
     await onPage(p, () => document.querySelector('.af-way[data-v=doc]').getAttribute('aria-checked') === 'true', null, 'a document’s way chosen', {ms: 5000});
     await still(() => p.evaluate(() => { const c = document.querySelector('#flow > [data-step].dk-current'); return [c && c.id, Math.round(scrollY),
       c && Math.round(c.getBoundingClientRect().top)]; }), 'the next step standing', {quiet: 250, ms: 10000}); }},
  {name: 'add a document (written here)', at: '/m/docs/add/', shelf: '/studio/', into: async () => {}},
  {name: 'add a video (its languages held)', at: '/m/videos/add/', shelf: '/m/videos/', into: async () => {}},
];
for (const form of ['phone', 'phone-sideways', 'tablet', 'tablet-sideways']) {
  await dev.turn(form);
  for (const f of FLOWS) {
    // three ways out, each from the page held
    for (const way of ['back', 'home', 'more']) {
      await fresh();                     // the add from its start: the last case's draft (kept, as it must be) gone
      await open(f.at);
      await f.into();
      await holdAll(STUCK);
      // a change the draft has to write: the page has something to send on the way out
      await p.evaluate(() => { const i = document.querySelector('#flow input[type=text], #flow input[type=url], #flow textarea');
                               if (i) { i.value = (i.value || '') + 'x'; i.dispatchEvent(new Event('input', {bubbles: true})); } });
      let r;
      if (way === 'back') r = await timed(() => p.evaluate(() => window.ParsehPage.onBack()), f.shelf);
      else if (way === 'home') r = await timed(() => tap('.dk-bar [data-dk-bar-item=home]'), '/');
      else r = await timed(async () => { await tap('.af-more'); await sheetIn('Back to the shelf', '⋯ open');
                                          await p.locator('.dk-sheet.dk-in button', {hasText: 'Back to the shelf'}).first().tap(); }, f.shelf);
      await letGo(STUCK);
      // a step back first, where the flow had gone on a step (the registry): then the page
      if (way === 'back' && r.answer === true && !r.moved) r = await timed(() => p.evaluate(() => window.ParsehPage.onBack()), f.shelf);
      const want = way === 'home' ? '/' : f.shelf;
      expect(`${form}: ${f.name}: ${way === 'more' ? '⋯ → Back to the shelf' : way === 'home' ? '⌂' : 'back'} leaves within ${LIMIT} ms, to ${want}`,
            r.moved && r.to === want && r.ms <= LIMIT, JSON.stringify(r));
    }
  }
}
await dev.turn('phone');
expect('the server\'s answers were held in D (the page had something to wait for)', holding >= 12, String(holding));

/* ---------------- E. nothing typed is lost */
console.log('E. what was typed goes with the page');
for (const [name, at, field, shelf] of [['a video\'s link', '/m/videos/add/', '#v-url', '/m/videos/']]) {
  await fresh();
  await open(at);
  // to the step that has the field: the source first (YouTube), the link's step
  const ok = await p.evaluate(f => !!document.querySelector(f), field);
  if (!ok) { expect(`${name}: the field is there`, false, field); continue; }
  await p.evaluate(() => { const b = document.querySelector('.af-way[data-v=yt]'); if (b) b.click(); });
  // the link's step on the screen, standing
  await still(() => p.evaluate(f => { const i = document.querySelector(f); return i && i.getClientRects().length ? Math.round(i.getBoundingClientRect().top) : null; }, field),
              'the link\'s step', {quiet: 250, ms: 10000});
  await holdAll(['**/__drafts/**']);
  const typed = 'https://youtu.be/kEp7Ab3dE9f';
  await p.evaluate(([f, v]) => { const i = document.querySelector(f); i.value = v; i.dispatchEvent(new Event('input', {bubbles: true})); }, [field, typed]);
  // at once, before the draft's own write (600 ms after the last key)
  const r = await timed(() => p.evaluate(() => window.ParsehPage.onBack()), shelf);
  let r2 = r;
  if (r.answer === true && !r.moved) r2 = await timed(() => p.evaluate(() => window.ParsehPage.onBack()), shelf);
  await letGo(['**/__drafts/**']);
  expect(`${name}: back left within ${LIMIT} ms with the change not yet written`, r2.moved && r2.ms <= LIMIT, JSON.stringify(r2));
  // the way out's keepalive draft reached the server; opened again, the add asks the server for it and puts it in
  await until(() => reaching === 0, 'the draft sent on the way out reaching the server', {ms: 30000, every: 50});
  const asked = p.waitForResponse(r => r.request().method() === 'GET' && decodeURIComponent(r.url()).endsWith('/__drafts/add:video'), {timeout: 30000});
  await open(at);
  await asked;
  await still(() => p.evaluate(f => (document.querySelector(f) || {}).value || '', field), 'the field after the draft came back', {quiet: 300, ms: 10000});
  const back = await p.evaluate(f => (document.querySelector(f) || {}).value || '', field);
  expect(`${name}: opened again, the add has what was typed`, back === typed, JSON.stringify(back));
  await fresh();
}

/* ---------------- F. a back handler that throws has not taken back (a0.7.5) */
console.log('F. a back handler that throws');
const consoleErrors = [];
const onConsole = m => { if (m.type() === 'error') consoleErrors.push(m.text()); };
p.on('console', onConsole);
await open('/m/books/');
const f1 = await p.evaluate(() => {
  window.__good = 0; window.__errs = [];
  window.addEventListener('error', e => window.__errs.push(String(e.error && e.error.message || e.message)));
  const before = window.ParsehPage.backs();
  window.ParsehPage.pushBack(() => { window.__good++; return true; });
  window.ParsehPage.pushBack(() => { throw new Error('broken back handler'); });
  const answer = window.ParsehPage.onBack();
  return {answer, good: window.__good, errs: window.__errs.slice(), left: window.ParsehPage.backs() - before};
});
await sleep(300);   // the thing held: the page stays (no navigation) for 0.3 s after a back its good handler took
// the console's line comes to this side on its own time: waited for, the check below says whether it came
await until(() => consoleErrors.some(t => /back handler threw/.test(t)), 'the console line', {ms: 5000}).catch(() => {});
expect('a throwing handler above a good one: back reaches the good one, the page stays',
      f1.answer === true && f1.good === 1 && path() === '/m/books/', JSON.stringify(f1));
expect('... the throwing one is left in place, the good one taken off (one step)', f1.left === 1, JSON.stringify(f1));
expect('... the error is reported as uncaught (the window\'s error event)', f1.errs.some(t => /broken back handler/.test(t)),
      JSON.stringify(f1.errs));
expect('... and said in the console', consoleErrors.some(t => /back handler threw/.test(t)), JSON.stringify(consoleErrors));
await open('/m/books/add/');
const f2 = await timed(() => p.evaluate(() => {
  window.ParsehPage.pushBack(() => { throw new Error('the only handler, broken'); });
  return window.ParsehPage.onBack();
}), '/m/books/');
expect('a throwing ONLY handler: back goes up to the parent (/m/books/)', f2.answer === true && f2.moved && norm(f2.to) === '/m/books/',
      JSON.stringify(f2));
p.off('console', onConsole);

/* ---------------- the suite's own check: the old back fails D */
console.log('the suite\'s own check: the old back');
await p.route('**/lib/addflow.js', async route => {
  const resp = await route.fetch();
  let t = await resp.text();
  t = t.replace("{label: 'Back to the shelf', run: function () { F.leave(o.shelf); }}",
                "{label: 'Back to the shelf', run: function () { F.flush().then(function () { location.href = o.shelf; }); }}");
  await route.fulfill({response: resp, body: t});
});
await fresh();
await open('/m/decks/add/');
await holdAll(STUCK);
await tap('.af-way[data-v=doc]');                             // a choice the draft has to write (its write: 600 ms on)
const old = await timed(async () => { await tap('.af-more'); await sheetIn('Back to the shelf', '⋯ open');
                                      await p.locator('.dk-sheet.dk-in button', {hasText: 'Back to the shelf'}).first().tap(); }, '/exercises/');
await letGo(STUCK);
await p.unroute('**/lib/addflow.js');
expect('with the old way out (the draft\'s answer awaited), leaving a held page is NOT within ' + LIMIT + ' ms (the check catches it)',
      !(old.moved && old.ms <= LIMIT), JSON.stringify(old));

await dev.close();
done();
