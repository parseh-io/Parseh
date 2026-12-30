// SPDX-License-Identifier: GPL-3.0-or-later
/* A PAGE NOBODY HAS KEPT, FOLLOWED (lib/sw.js navigate, computerAnswers): at its short deadline the worker does not call the computer gone by
   itself, it asks the pages that are open; while one says that the computer answers it waits for the ask it made, up to the long
   deadline.  What a page answers: page/offline-away.mjs; the two joined: journey/offline-asked.mjs.  The deadlines are read from the file. */
import { clock, fn, script } from '../fn.mjs';
import { ROOT } from '../stage.mjs';

const text = Deno.readTextFileSync(ROOT + '/lib/sw.js'), of = name => +new RegExp('const ' + name + ' = (\\d+);').exec(text)[1];
const DEADLINE = of('DEADLINE'), PATIENT = of('PATIENT'), ASKED = of('ASKED'), HERE = 'http://127.0.0.1';
const flush = async () => { for (let i = 0; i < 60; i++) await null; };
/* a channel whose words arrive at once: between them there is only this process */
class Channel { constructor() { const a = {close() {}}, b = {close() {}}; a.postMessage = d => b.onmessage && b.onmessage({data: d}); b.postMessage = d => a.onmessage && a.onmessage({data: d}); this.port1 = a; this.port2 = b; } }

/* The worker with these pages open, the computer answering after `takes` ms (null: never; 'refused').  A page is what it does with the port. */
async function follow({takes = null, pages = [], path = '/studio/doc/one', nav = true}) {
  const on = {}, r = {asked: 0, put: 0, said: null, ms: 0, mine: true}, w = {};
  Object.assign(w, script('lib/sw.js', {addEventListener: (k, f) => { on[k] = f; }, skipWaiting() {}, registration: {}, location: new URL(HERE), MessageChannel: Channel,
    clients: {matchAll: async () => pages.map(p => ({postMessage: (_d, [port]) => { r.put++; p(port); }}))},
    caches: {match: async q => (q.url || q) === '/m/offline/' ? 'the offline page' : undefined, has: async () => false, keys: async () => [], open: async () => ({match: async () => undefined, put: async () => {}})},
    fetch: q => { if (q.url !== HERE + path) return new Promise(() => {}); r.asked++; return takes === 'refused' ? Promise.reject(new TypeError('Failed to fetch')) : new Promise(go => takes !== null && clock.due.push({f: () => go({ok: true, the: 'page', clone() { return this; }}), at: clock.now + takes, id: ++clock.n, every: 0})); }}));
  let answer = null;
  const began = clock.now;
  on.fetch({request: {method: 'GET', url: HERE + path, mode: nav ? 'navigate' : 'cors', destination: nav ? 'document' : '', headers: new Headers()}, respondWith: p => { answer = p; }, waitUntil() {}});
  if (!answer) return {...r, mine: false};
  answer.then(a => { r.said = a.the || a; r.ms = clock.now - began; }, e => { r.said = 'threw ' + e.message; r.ms = clock.now - began; });
  for (await flush(); !r.said && clock.now - began < PATIENT * 2; await flush()) clock.move(50);
  return r;
}
const there = port => port.postMessage({state: 'there'}), gone = port => port.postMessage({state: 'away'}), mute = () => {};
const OFFLINE = 'the offline page', near = (t, r, ms, name) => t.ok(r.ms >= ms && r.ms <= ms + 100, name, r.ms);

fn('worker: a computer that is alive and slow', async t => {
  const r = await follow({takes: 6000, pages: [there]});
  t.eq([r.said, r.asked, r.put], ['page', 1, 1], 'the page opens, and the computer was asked for it once: the worker waits for the ask it made');
  near(t, r, 6000, 'as soon as it comes');
  const two = await follow({takes: 6000, pages: [mute, there]});
  t.eq(two.said, 'page', 'one page that says it answers is enough, whatever the others say');
  const quick = await follow({takes: 2000, pages: [there]});
  t.eq([quick.said, quick.put], ['page', 0], 'before the deadline nobody is asked');
});
fn('worker: a computer slower than the long deadline', async t => {
  const r = await follow({takes: PATIENT + 4000, pages: [there]});
  t.eq([r.said, r.asked], [OFFLINE, 1], 'it is given up on, and was asked once in all those seconds');
  near(t, r, PATIENT, 'at the long deadline');
});
fn('worker: a computer the page has judged gone', async t => {
  const r = await follow({pages: [gone]});
  t.eq(r.said, OFFLINE, 'the page that says Parseh cannot be reached');
  near(t, r, DEADLINE, 'at the short deadline, and no later');
});
fn('worker: a page that cannot say', async t => {
  const r = await follow({takes: 6000, pages: [mute]});
  t.eq(r.said, OFFLINE, 'a silence is a no');
  near(t, r, DEADLINE + ASKED, 'after the deadline and one question, far below the long one');
});
fn('worker: no page of Parseh open', async t => {
  const r = await follow({takes: 6000});
  t.eq(r.said, OFFLINE, 'there is nobody to ask');
  near(t, r, DEADLINE, 'the short deadline is the end of it');
});
fn('worker: a computer that refuses', async t => {
  const r = await follow({takes: 'refused', pages: [there]});
  t.eq([r.said, r.ms, r.put], [OFFLINE, 0, 0], 'the offline page at once, and nobody is asked');
});
fn('worker: what it leaves to the browser', async t => {
  for (const [path, nav, what] of [['/__activity', false, 'the page’s one question, which must hear the network itself'], ['/studio/download/one/html', true, 'a document’s page made when it is asked for'], ['/api/backup', true, 'a backup']])
    t.eq((await follow({path, nav, pages: [there]})).mine, false, what);
});
