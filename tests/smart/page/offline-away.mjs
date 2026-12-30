// SPDX-License-Identifier: GPL-3.0-or-later
/* IS THE COMPUTER THERE?  What a page makes of its one question, /__activity (lib/activity.js), and what it shows of it (lib/keep.js).  The owner:
   "Offline will mean drastic things usually, it's not a status that should change fast ... We should not talk of offline for simply having a slow
   connection."  So a computer that REFUSES is away at the third refusal, one that is SILENT after 45 s, one that is SLOW never; and a page
   opened afresh never inherits what the page before found.  The worker's side: fn/offline-worker.mjs; both joined: journey/offline-asked.mjs. */
import { page } from '../stage.mjs';

const ASK = /^GET \/__activity/, HUB = {scene: 'offline/pages', form: 'mobile'};
/* every state this document has been in, from its first line: [the mark, offline, ↻, checking…, lib/keep.js at work] */
const watch = t => t.page.addInitScript(() => {
  // (how a page was opened is the browser's to say, which the stage's clock hides: the same address twice is a refresh.  The browser's own word: journey/offline-asked.mjs)
  const how = sessionStorage.getItem('last') === location.pathname ? 'reload' : 'navigate';
  sessionStorage.setItem('last', location.pathname);
  performance.getEntriesByType = k => k === 'navigation' ? [{type: how}] : [];
  let started = false;                            // lib/keep.js begins when the page has been read, and draws nothing before
  window.addEventListener('DOMContentLoaded', () => { started = true; });         // (the window hears it after everyone on the page)
  const S = window.__was = [], drawn = s => [...document.querySelectorAll(s)].some(e => e.getClientRects().length > 0);
  const look = () => { const h = document.documentElement, now = [h && h.getAttribute('data-parseh-away'), drawn('.kp-off'), drawn('.kp-again'), drawn('.kp-wait'), !!window.ParsehKeep && started];
    if (JSON.stringify(now) !== JSON.stringify(S.at(-1))) S.push(now); };
  new MutationObserver(look).observe(document, {attributes: true, childList: true, subtree: true});
  document.addEventListener('parseh:reach', look);
});
const now = t => t.see(() => { const drawn = s => [...document.querySelectorAll(s)].some(e => e.getClientRects().length > 0), m = JSON.parse(localStorage.getItem('parseh_away') || 'null'), r = ParsehActivity.reach();
  return {mark: document.documentElement.getAttribute('data-parseh-away'), off: drawn('.kp-off'), again: drawn('.kp-again'), checking: drawn('.kp-wait'), state: r.state, why: r.why, kept: m && m.away, keptWhy: m && m.why,
    refreshed: performance.getEntriesByType('navigation')[0]?.type === 'reload'}; });
const was = t => t.see(() => window.__was);
const shows = s => [s.mark, s.off, s.again, s.checking];
const HERE = [null, false, false, false], CHECKING = [null, false, false, true], AWAY = ['confirmed', true, true, false];
/* the page's clock goes on until it has asked for the nth time */
async function asks(t, h, n) { for (let i = 0; h.seen < n && i < 300; i++) await t.move(100); return h.seen; }
async function away(t) { const h = t.holdAnswer(ASK, {lose: 'before'}); await asks(t, h, 3); return h; }
const write = t => t.see(async () => { try { return {status: (await Parseh.ask('/__prefs', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'})).status}; } catch (e) { return {away: !!e.away}; } });

page('away: the computer is switched off', HUB, async t => {
  await watch(t);
  await t.open('/?mode=mobile');
  t.eq(shows(await now(t)), HERE, 'with the computer there the page says nothing about it');
  const h = t.holdAnswer(ASK, {lose: 'before'});
  await asks(t, h, 1);
  t.eq(shows(await now(t)), HERE, 'one refusal is no verdict');
  await t.move(2100);
  t.eq(h.seen, 2, 'it is asked again two seconds later');
  t.eq(shows(await now(t)), HERE, 'and two are none');
  await asks(t, h, 3);
  const s = await now(t);
  t.eq(shows(s), AWAY, 'the third in a row is: the offline chip, and ↻ beside it');
  t.eq([s.why, s.kept, s.keptWhy], ['refused', true, 'refused'], 'the refusals said so, and it is written down for the page that comes next');
  t.eq(await write(t), {away: true}, 'something written on a page that knows fails at once');
  t.eq(t.wrote(/__prefs/).length, 0, 'and is not sent');
  await h.go();
  await t.move(16000);
  const b = await now(t);
  t.eq(shows(b), AWAY, 'with the computer back the page stays the offline version while it is open');
  t.eq(b.kept, false, 'and for the next page it writes down what it found: there');
});

page('away: the computer answers nothing', HUB, async t => {
  await watch(t);
  await t.open('/?mode=mobile');
  const h = t.holdAnswer(ASK);
  await asks(t, h, 1);
  await t.move(5400);
  t.eq([shows(await now(t)), (await now(t)).state], [CHECKING, 'slow'], 'five seconds of silence: “checking…”, and online');
  t.eq(h.seen, 1, 'and still the same one question: never a pile of them');
  await t.move(24900);
  t.eq(shows(await now(t)), CHECKING, 'half a minute of it is still not offline');
  t.eq(h.seen, 3, 'a question is cut after fifteen seconds and asked again');
  await t.move(13700);
  t.eq([shows(await now(t)), (await was(t)).filter(x => x[0] || x[1])], [CHECKING, []], 'nor are 44 seconds, and it was not said for one moment of them');
  await t.move(2000);
  const s = await now(t);
  t.eq([shows(s), s.why], [AWAY, 'silent'], 'after 45 seconds and three questions it is: offline, and “checking…” gone');
});

page('away: the computer is slow, and every answer late', HUB, async t => {
  await watch(t);
  let checked = 0, asked = 0;
  for (const path of ['/?mode=mobile', '/m/books/', '/m/kept/', '/m/videos/']) {
    await t.open(path);
    for (let i = 0; i < 4; i++) {                              // eight seconds each: more than half a minute of this page
      const h = t.holdAnswer(ASK);
      asked += await asks(t, h, 1);
      await t.move(8000);
      checked += (await now(t)).checking;
      await h.go();
    }
    const h = t.holdAnswer(/POST \/__prefs/), w = write(t);
    await t.move(8000);
    await h.go();
    t.eq([await w, (await was(t)).filter(x => x[0] || x[1])], [{status: 200}, []], `${path}: never offline for a moment, and what is written is waited for`);
  }
  t.eq([asked, checked], [16, 16], '“checking…” is what a late answer shows');
  t.eq((await now(t)).kept, false, 'and nothing but “there” is written down for the next page');
});

page('away: the browser says that there is no network', HUB, async t => {
  await t.open('/?mode=mobile');
  const h = t.holdAnswer(ASK, {lose: 'before'});
  await t.page.context().setOffline(true);
  await asks(t, h, 1);
  const s = await now(t);
  t.eq([shows(s), s.why, h.seen], [AWAY, 'no network', 1], 'no network and one question that fails: offline at once');
  await t.page.context().setOffline(false);
  await h.go();
  await t.move(1500);
  t.eq(shows(await now(t)), AWAY, 'the network back, the page is still the offline version it became');
});

const BEFORE = {parseh_away: JSON.stringify({at: Date.parse('2026-01-15T09:00:00Z') / 1000, away: true, trusted: 180, why: 'refused'})};
page('away: what the page before found refuses no writing', {...HUB, storage: BEFORE}, async t => {
  const h = t.holdAnswer(ASK);
  await t.open('/m/books/');
  t.eq((await now(t)).mark, 'assumed', 'the page opens on what the page before found, and only assumes it');
  t.eq([await write(t), (await now(t)).mark], [{status: 200}, 'assumed'], 'something written in that first breath goes to the computer, which answers it');
  await h.go();
  t.eq(shows(await now(t)), HERE, 'and the first answer corrects the page');
});
page('away: nor on a deck of exercises', {...HUB, storage: BEFORE, refusals: [/__nothing__/]}, async t => {
  t.holdAnswer(ASK);
  await t.open(t.notes.deck);
  const d = await t.see(async () => { const was = document.documentElement.getAttribute('data-parseh-away'); try { await api('/api/decks/__nothing__/__nothing__/items', {method: 'POST', json: {}}); return {was, status: 200}; } catch (e) { return {was, status: e.status || 0, away: !!e.away}; } });
  t.ok(d.was === 'assumed' && !d.away && d.status > 0, 'a deck’s writing in its first breath reaches the computer too', d);
});

for (const path of ['/?mode=mobile', '/m/kept/']) page(`away: ${path} is opened afresh`, HUB, async t => {
  await watch(t);
  await t.open(path);
  let h = await away(t);
  t.eq(shows(await now(t)), AWAY, 'it was offline');
  await t.reload();
  const first = await now(t);
  t.eq([first.refreshed, shows(first)], [true, CHECKING], 'refreshed with the computer still gone: “checking…” until it is known');
  await asks(t, h, h.seen + 2);
  t.eq(shows(await now(t)), AWAY, 'and offline again at the third refusal');
  t.eq((await was(t)).filter(x => x[0] === 'assumed' || x[4] && !x[0] && !x[1] && !x[3]), [], 'without a moment of looking online, and without taking up what was remembered');
  await h.go();
  await t.reload();
  const s = await now(t);
  t.eq([shows(s), s.kept], [HERE, false], 'refreshed with the computer back: online, and written down so');
  t.eq((await was(t)).filter(x => x[0] || x[1]), [], 'with nothing of the offline state it had');
});

page('away: ↻ beside the chip', HUB, async t => {
  await watch(t);
  await t.open('/?mode=mobile');
  await (await away(t)).go();
  await t.press('.kp-again');
  const s = await now(t);
  t.eq([s.refreshed, shows(s)], [true, HERE], 'it opens the page afresh, and it comes up online');
});

page('away: a page refreshed while the computer answers nothing', HUB, async t => {
  await watch(t);
  await t.open('/?mode=mobile');
  const h = t.holdAnswer(ASK);
  await asks(t, h, 1);
  await t.move(46000);
  t.eq((await now(t)).why, 'silent', 'it was offline by silence');
  await t.reload();
  t.eq(shows(await now(t)), CHECKING, 'refreshed: “checking…” at once');
  await t.move(43000);
  t.eq(shows(await now(t)), CHECKING, 'and still after 43 seconds: only time tells silence from slowness');
  await t.move(3000);
  t.eq([shows(await now(t)), (await was(t)).filter(x => x[4] && !x[0] && !x[1] && !x[3])], [AWAY, []], 'then offline again, with never a moment of looking online');
});

/* THE WORKER'S QUESTION, put to the page as lib/sw.js puts it: does the computer answer NOW? */
page('away: the worker asks the page whether the computer answers', HUB, async t => {
  await t.open('/?mode=mobile');
  const put = () => t.see(() => { const c = new MessageChannel(), at = (window.__told ||= []).push([]) - 1; c.port1.onmessage = e => __told[at].push(e.data.state);
    navigator.serviceWorker.dispatchEvent(new MessageEvent('message', {data: {reachAsk: true}, ports: [c.port2]})); });
  const told = () => t.see(() => new Promise(go => { const c = new MessageChannel(); c.port1.onmessage = () => go(window.__told); c.port2.postMessage(0); }));
  await put();
  await t.settle();
  t.eq(await told(), [['there']], 'it asks at once, and says that it does');
  const h = t.holdAnswer(ASK);
  await put(); await put();
  await t.move(1500);
  t.eq([await told(), h.seen], [[['there'], [], []], 1], 'it answers from no memory: while nothing is heard it says nothing, and asks once for however many ask it');
  await h.go();
  t.eq(await told(), [['there'], ['there'], ['there']], 'and says so when the answer comes');
  await t.see(() => { Object.defineProperty(document, 'hidden', {configurable: true, get: () => true}); document.dispatchEvent(new Event('visibilitychange')); });
  await put();
  await t.move(1500);
  t.eq([(await told())[3], (await now(t)).state], [[], 'there'], 'a page behind another asks nothing, and says nothing: what it last found is old');
  await t.see(() => { delete document.hidden; document.dispatchEvent(new Event('visibilitychange')); });
  const lost = await away(t), asked = lost.seen;
  await put();
  t.eq([(await told())[4], lost.seen], [['away'], asked], 'a page that has judged it away says that at once, and asks nothing');
});
