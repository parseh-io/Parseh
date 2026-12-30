// SPDX-License-Identifier: GPL-3.0-or-later
/* THE TEST'S CLOCK UNDER AN OLD SUITE, not a line of which changes (a0.8.8).  Internal: under tests/, which no release carries.

     deno run -A --preload tests/smart/under.mjs tests/words_sets.mjs

   One clock for the suite, its pages and its servers, and it goes on only when everybody waits.  The suite's own Date,
   performance.now, setTimeout and setInterval read it; so do the pages (Playwright's clock) and every server started through
   tests/lib/bindfree.py (under.py).  Servers, ports and folders are the real ones.

     * WHO WAITS is looked at, not guessed by a time: the pages have drawn and have all they asked for, the servers' threads
       stand, no program of the suite's runs, and the suite itself has asked for nothing new.  Then the clock goes to the next
       hour somebody waits for, STEP at the most (STRIDE where no page has an hour of its own before), and all that is looked at again.
     * A LIMIT (waitForSelector's 30 s, until()'s 20 s) is of this clock.  A slow computer runs none down.
     * A CALL TO A PAGE finds it at rest, and costs one frame of its time: a page is never looked at half drawn.
   PARSEH_UNDER_TELL=1 says at the end how far the clock went, and in how long, and each question it gave up waiting for. */
import { chromium } from 'npm:playwright-core@1.52.0';
import { AsyncLocalStorage } from 'node:async_hooks';
import { createRequire } from 'node:module';
import { inPage, stands, stillFor } from './stage.mjs';
import { playing } from './playing.mjs';

const TELL = Deno.env.get('PARSEH_UNDER_TELL');
const FRAME = 17, STEP = 100, STRIDE = 1000, LOOKS = 12, WORDS = 40, HANG = 10000, FAR = 4000;       // ms of the clock, ms, looks with nothing new, words with a page, real ms
const real = {Date: globalThis.Date, timeout: globalThis.setTimeout, clear: globalThis.clearTimeout, interval: globalThis.setInterval, unevery: globalThis.clearInterval, fetch: globalThis.fetch, now: performance.now.bind(performance)};
const START = real.Date.now(), BORN = real.now(), own = new AsyncLocalStorage(), pause = ms => new Promise(go => real.timeout(go, ms));
let gone = 0, version = 0, steps = 0;                         // ms gone by; how often the suite did something

/* ---------------------------------------------------------------- the suite's clock */
const now = () => START + gone, timers = new Map();
let last = 0;
class SuiteDate extends real.Date { constructor(...a) { if (a.length) super(...a); else super(now()); } static now() { return now(); } }
Object.defineProperty(SuiteDate, 'name', {value: 'Date'});
globalThis.Date = SuiteDate;
performance.now = () => BORN + gone;
const timer = (fn, ms, args, every) => { const id = 1e9 + ++last; ms = Math.max(every ? 1 : 0, +ms || 0); timers.set(id, {at: now() + ms, fn, args, every: every ? ms : 0}); version++; go(); return id; };
globalThis.setTimeout = (fn, ms, ...a) => timer(fn, ms, a, false);
globalThis.setInterval = (fn, ms, ...a) => timer(fn, ms, a, true);
globalThis.clearTimeout = id => { if (!timers.delete(id)) real.clear(id); };
globalThis.clearInterval = id => { if (!timers.delete(id)) real.unevery(id); };

/* ---------------------------------------------------------------- what the suite does in the computer's time */
let working = 0;                                              // files it reads, programs it runs to their end
const work = (o, names) => { for (const n of names) { const f = o[n]; if (typeof f === 'function') o[n] = function (...a) { const p = f.apply(this, a); if (!p || typeof p.then !== 'function') return p; working++; const end = () => { working--; version++; }; p.then(end, end); return p; }; } };
work(Deno, ['readTextFile', 'readFile', 'writeTextFile', 'writeFile', 'mkdir', 'remove', 'rename', 'copyFile', 'stat', 'lstat', 'realPath', 'makeTempDir', 'makeTempFile', 'symlink', 'utime', 'chmod']);
const others = new Set();                                     // what it started and did not wait for
const programs = new Set(), DenoCommand = Deno.Command;
/* does it wait?  Every thread of it and of what it started sleeps, and none has had the processor since the last look */
function waits(r) {
  let spent = 0, still = true;
  const of = pid => { try { for (const t of Deno.readDirSync(`/proc/${pid}/task`)) {
    const s = Deno.readTextFileSync(`/proc/${pid}/task/${t.name}/stat`).replace(/^.*\) /s, '').split(' ');
    spent += +s[11] + +s[12]; if (/[RD]/.test(s[0])) still = false;
    for (const k of Deno.readTextFileSync(`/proc/${pid}/task/${t.name}/children`).split(' ').filter(Boolean)) of(+k);
  } } catch (_) { /* it has ended */ still = false; } };
  of(r.pid); const same = still && spent === r.spent; r.spent = spent; return same;
}
const starting = new Set();                                   // servers begun that do not answer to the clock yet: the time stands for them
const begun = pid => { if (starting.delete(pid)) { working--; version++; } };
Deno.Command = class extends Deno.Command {
  constructor(cmd, o) { super(cmd, o); this.said = [cmd, o]; this.serves = (o && o.args || []).some(a => /\/?bindfree\.py$/.test(String(a))); }
  spawn() { const p = super.spawn(), r = {pid: p.pid, spent: -1}; others.add(r); const end = () => others.delete(r); p.status.then(end, end); if (this.serves) { starting.add(p.pid); working++; p.status.then(() => begun(p.pid), () => begun(p.pid)); } return p; }
  /* one run to its end holds the time as a file does, but where it asks a server that itself waits for an hour: then it is
     a question kept open like a page's */
  async output() {
    const [cmd, o] = this.said, p = new DenoCommand(cmd, {stdin: 'null', stdout: 'piped', stderr: 'piped', ...o}).spawn(), r = {pid: p.pid, name: [cmd, ...(o && o.args || [])].join(' ').slice(0, 120), spent: -1};
    programs.add(r); version++; go();
    try { return await p.output(); } finally { programs.delete(r); version++; }
  }
};
const asked = new Set();                                      // what the suite fetched by itself, unanswered
globalThis.fetch = (...a) => { const r = {url: () => String(a[0] && a[0].url || a[0])}; asked.add(r); questions++; version++; go(); const p = real.fetch(...a), end = () => { asked.delete(r); version++; came(); }; p.then(end, end); return p; };

/* ---------------------------------------------------------------- its servers (under.py): each says who works in it, and the first hour one waits for */
const servers = new Set(), socket = Deno.makeTempDirSync({prefix: 'pu-'}) + '/clock';
const listener = Deno.listen({transport: 'unix', path: socket});
Deno.env.set('PARSEH_TEST_CLOCK', socket);
/* the hour, in a file every server reads (under.py, _Hour): one that has nothing to do is not asked at every step */
const hour = new Float64Array(1), hourFile = (() => { const f = socket.replace(/clock$/, 'now'); Deno.writeFileSync(f, new Uint8Array(8)); return Deno.openSync(f, {write: true}); })();
const tells = () => { hour[0] = now(); hourFile.seekSync(0, Deno.SeekMode.Start); hourFile.writeSync(new Uint8Array(hour.buffer)); };
tells();
globalThis.addEventListener('unload', () => { try { Deno.removeSync(socket.replace(/\/clock$/, ''), {recursive: true}); } catch (_) { /* gone */ } });
(async () => { for (;;) { let c; try { c = await listener.accept(); } catch (_) { return; } new Server(c); } })();
listener.unref();
class Server {
  constructor(conn) { this.conn = conn; this.buf = ''; this.turn = Promise.resolve(); servers.add(this); this.begun = this.line().then(l => { this.pid = l.pid; begun(l.pid); return this.conn.write(new TextEncoder().encode(JSON.stringify({start: now()}) + '\n')); }).catch(() => servers.delete(this)); }
  async line() {
    for (;;) {
      const i = this.buf.indexOf('\n');
      if (i >= 0) { const l = this.buf.slice(0, i); this.buf = this.buf.slice(i + 1); return JSON.parse(l); }
      const b = new Uint8Array(4096), n = await this.conn.read(b);
      if (n === null) throw Error('gone');
      this.buf += new TextDecoder().decode(b.subarray(0, n));
    }
  }
  stands() { try { return /^\d+ \(.*\) [TtZX]/.test(Deno.readTextFileSync(`/proc/${this.pid}/stat`)); } catch (_) { return true; } }
  /* its clock is brought to ours; -> {busy: [who works], next: ms} once it has said so; a server stopped by a signal says nothing */
  get idle() { return !this.last?.programs && this.stood === `${questions} ${working}` && (this.last.next === null || this.last.next > now()); }
  async at() { const heard = `${questions} ${working}`, r = await this.ask(); this.stood = r.busy.length ? null : heard; return this.last = r; }
  async stand() { if (this.waits) return []; await this.conn.write(new TextEncoder().encode('{"tell": 1}\n')); return (await this.line()).stand; }
  async ask() {
    await this.begun;
    if (!servers.has(this)) return {busy: [], next: null};
    if (!this.waits) this.waits = this.conn.write(new TextEncoder().encode(JSON.stringify({now: now()}) + '\n')).then(() => this.line()).then(r => { if (r.failed) { console.error("FAIL: the clock in the suite's server: " + r.failed); Deno.exit(1); } return r; }).catch(() => { servers.delete(this); return {busy: [], next: null}; }).finally(() => { this.waits = null; });
    for (;;) { let t; const r = await Promise.race([this.waits, new Promise(go => { t = real.timeout(go, 200); })]); real.clear(t); if (r) return r; if (this.stands()) return {busy: [], next: null}; }
  }
}

/* ---------------------------------------------------------------- its pages */
const contexts = new Set(), pages = new Set(), flying = new Set(), kept = new WeakSet(), dialogs = new Set();
let dialogTold = () => {}, questions = 0;                     // how many the pages and the suite asked the servers
const keptFrom = new WeakMap();                                // a page -> what it waits for and nobody brings
const mine = fn => own.run(true, fn);
async function takeIn(ctx) {                                  // a context the suite made: its time is ours
  await mine(async () => {
    await ctx.addInitScript(inPage); await ctx.addInitScript(playing);
    await ctx.clock.install({time: now()}); await ctx.clock.pauseAt(now() + 1); await ctx.addInitScript(stands);
  });
  contexts.add(ctx); ctx.on('close', () => contexts.delete(ctx));
  const page = q => { pages.add(q); q.on('close', () => { pages.delete(q); for (const r of flying) if (whose(r) === q) flying.delete(r); });
    q.on('framenavigated', f => { if (f === q.mainFrame()) { come = true; for (const c of calls) if (c.page === q._guid) c.goes = false; } if (f === q.mainFrame()) for (const r of flying) if (whose(r) === q && !r.isNavigationRequest()) flying.delete(r); }); };
  ctx.pages().forEach(page); ctx.on('page', page);
  const done = r => { if (flying.delete(r)) came(); };
  ctx.on('request', r => { questions++; if (whose(r)) flying.add(r); });
  ctx.on('response', r => { if (/^(fetch|xhr|ping|other|eventsource)$/.test(r.request().resourceType())) done(r.request()); });
  ctx.on('requestfinished', done); ctx.on('requestfailed', done);
  return ctx;
}
/* what is on its way is waited for by its word, and looked for again after so many ms when none comes */
let came = () => {};
const word1 = ms => new Promise(go => { const t = real.timeout(go, ms); came = () => { real.clear(t); go(); }; });
const whose = r => { try { return r.frame().page(); } catch (_) { return null; } };
const lookAt = q => { looking.pages.add(q); return lookOne(q).finally(() => looking.pages.delete(q)); };
/* the page the suite is at is looked at whole; one it left open behind it says in a word whether anything of it is to come */
let front = null;
const pageOf = o => { for (let x = o; x; x = x._parent) { if (x._type === 'Page') return x; if (x._page) return x._page; } return null; };
const lookOne = q => q === front || pages.size === 1 ? lookWhole(q) : word(q).then(s => !s || /^0,(complete|interactive)$/.test(s) ? {busy: false, shape: ''} : lookWhole(q), () => lookWhole(q));
/* A page that is leaving for one that has not arrived gives no word at all: the browser library keeps it back.  It is let be
   till it has arrived, and what it was asked meanwhile is one question, not one at every look */
const mute = new Map(), leaving = q => [...flying].some(r => r.isNavigationRequest() && whose(r) === q) || [...calls].some(c => c.goes && c.page === q._guid);
const said = async (q, fn, arg, other) => {
  if (mute.has(q)) { if (leaving(q)) return other; await mute.get(q); }
  const p = mine(() => q.evaluate(fn, arg)); p.catch(() => {});
  // (told to go, it may not have asked for the other page yet: whether it leaves is seen when it gives no word)
  for (const none = {}; !leaving(q);) { let t; const r = await Promise.race([p, new Promise(go => { t = real.timeout(() => go(none), 200); })]); real.clear(t); if (r !== none) return r; }
  let t; const none = {}, r = await Promise.race([p, new Promise(go => { t = real.timeout(() => go(none), 1000); })]); real.clear(t);
  if (r !== none) return r;
  mute.set(q, p.catch(() => {}).then(() => { mute.delete(q); })); return other;
};
const word = q => said(q, () => window.__stage ? __stage.still() : '', null, '');
const lookWhole = q => { const a = acted, live = acting; return lookNow(q, !live && seenAt.get(q) === a).then(l => { if (l && l.did && !live) seenAt.set(q, a); return l; }); };
const seenAt = new WeakMap(); let acted = 0, acting = 0;         // what the suite did to its pages, and does
const lookNow = (q, lazy) => said(q, lazy => window.__stage ? window.__stage.look(lazy) : {busy: false, shape: document.readyState}, lazy, {busy: false, shape: 'leaving'}).catch(e => q.isClosed() ? null : {busy: /navigat|destroyed/i.test(e.message), shape: ''});
const cost = {};
const timed = (name, fn) => async (...a) => { const t = real.now(); try { return await fn(...a); } finally { const c = cost[name] = cost[name] || [0, 0]; c[0]++; c[1] += real.now() - t; } };
const look = timed('look', looked), rest = timed('rest', rested), tick = timed('tick', ticked);
async function looked() {
  looking = {at: real.now(), servers: true, pages: new Set()};
  // (where one has something to do all are asked: it may have asked another, which no page did)
  const ask = programs.size || [...flying, ...asked].some(r => !kept.has(r)) || [...servers].some(s => !s.idle);
  const told = ask ? await Promise.all([...servers].map(s => s.at())) : [...servers].map(s => s.last);
  looking.servers = false;
  let open; const said = new Promise(go => { open = go; dialogTold = () => go(null); });
  if (dialogs.size) open(null);
  const ofPage = [...pages], all = await Promise.race([Promise.all(ofPage.map(lookAt)), said]) || [];
  looking = null;
  const next = told.map(s => s.next).filter(n => n !== null);
  // (what a page still waits for, when it was found to be kept from it, is not on its way: see rested)
  all.forEach((l, i) => { if (l && l.busy && l.due && keptFrom.get(ofPage[i]) === l.due) l.busy = false; });
  const holds = told.reduce((n, s) => n + (s.holds || 0), 0), idle = [...programs].map(waits), stuck = programs.size && idle.every(Boolean) && holds >= programs.size;
  const run = programs.size > 0 && !stuck;
  return {at: idle.some(x => !x), held: holds - (stuck ? programs.size : 0) + (fetching ? 0 : routes.size), hard: working > 0 || run || told.some(s => s.busy.length), due: all.map((l, i) => [ofPage[i], l && l.busy ? l.due : null]),
    busy: working > 0 || run || told.some(s => s.busy.length) || all.some(l => l && l.busy), who: [...told.flatMap(s => s.busy.map(b => 'the server: ' + b)), ...[...programs].map(r => 'a program of the suite: ' + r.name), ...(working ? [starting.size ? 'a server of the suite, which is starting' : 'the suite: a file or a program'] : []), ...all.filter(l => l && l.busy).map(l => 'a page: ' + l.shape.slice(0, 120))],
    shape: all.map(l => l && l.shape).join(' || '), next: next.length ? Math.min(...next) : null, playing: all.some(l => l && l.playing),
    pageNext: Math.min(...all.map(l => l && typeof l.next === 'number' ? l.next : Infinity), ...(all.some(l => l && l.next === undefined) ? [0] : []))};
}
const tellStand = async () => { for (const s of servers) console.error((await s.stand()).map(x => '    ' + x).join('\n')); };
/* All that comes in the computer's time has come -> the last look, or null when the suite did something meanwhile */
async function rested(was) {
  // most answers are there in a few ms: they are waited for before anybody is asked who keeps them
  for (let k = 0; k < 5 && !working && [...flying, ...asked].some(r => !kept.has(r)); k++) { await word1(8); if (was !== undefined && version !== was) return null; }
  for (let t0 = real.now(), calm = 0, shape = null, nap = 1; ;) {
    const l = await look();
    if (was !== undefined && version !== was) return null;
    calm = l.hard || l.shape !== shape ? 0 : calm + 1; shape = l.shape;
    // WHO KEEPS IT: as many questions are open as the servers and the suite say they hold, and the rest is not to come by waiting.
    // One nobody owns to is on its way, in a browser or a net that has not got to it: it is given FAR of the wall's time
    const open = flying.size + asked.size, owned = calm > 1 && open > 0 && open <= l.held, late = calm > LOOKS && real.now() - t0 > FAR;
    if (l.busy && !l.hard && (owned || late)) { l.busy = false; for (const [q, due] of l.due) if (due) keptFrom.set(q, due); }
    if (!l.busy) {
      const out = [...flying, ...asked].filter(r => !kept.has(r));
      if (!out.length) return l;                             // (a look of a page is two, with a frame between them)
      if (owned || late) { if (TELL && late) { await tellStand(); console.error(`given up after ${Math.round(real.now() - t0)} ms of the computer's: ${out.map(r => r.url()).join(', ')}`); } out.forEach(r => kept.add(r)); return l; }
    }
    if (!owned && !late) { await word1(nap); nap = Math.min(16, nap * 2); }
    seen = l; if (l.at || l.hard) t0 = worked = real.now();                              // a program of the suite works: long, and not standing
    if (real.now() - t0 > HANG) { t0 = real.now(); stood('it is looked at over and over'); }
  }
}
const routes = new Set(); let fetching = 0;                    // questions in the suite's own hands (page.route); what it asks for them
let looking = null, seen = null;                               // a look that has not come back; what the last one found
/* NOTHING STANDS FOR EVER, whatever holds it: this looks by the computer's time, beside all the rest.  Where for STANDS the
   clock took no step, the suite did nothing and nobody was seen at work, who is waited for is said, and it is a red; where
   somebody works all the while and no step comes of it, after WORKS */
const STANDS = 60000, WORKS = 600000;
let worked = real.now(), moved = real.now(), was = '';
const stood = how => console.error(`the clock stands (${how}): ` + (looking ? 'no word from ' + (looking.servers ? 'a server of the suite' : [...looking.pages].map(q => q.url()).join(', ') || 'nobody') : (seen && seen.who.join('; ')) || 'nothing says it works') +
  `; asked of the browser: ${[...calls].map(c => c.method).join(', ') || 'nothing'}; asked and not answered: ${[...flying, ...asked].map(r => r.url()).join(', ') || 'nothing'}`);
let beat = real.now();
Deno.unrefTimer(real.interval(() => {
  const t = real.now(), is = [steps, version, dialogs.size].join();
  if (is !== was || t - beat > 5000 + HANG / 2) { was = is; moved = worked = t; }          // (or this very program had no turn)
  beat = t;
  if ([...others, ...programs].map(waits).some(x => !x)) worked = t;
  if (working && !programs.size) return;                       // a file, or a server that starts: it has its own limit
  if (t - Math.max(moved, worked) < STANDS && t - moved < WORKS) return;
  stood('no step for ' + Math.round((t - moved) / 1000) + ' s');
  const end = () => { console.error('FAIL: nobody goes on'); Deno.exit(1); };
  real.timeout(end, 3000); tellStand().then(end, end);
}, 5000));

/* whether anything is still to come: one word of each page, for a call that finds it at rest most of the time */
const coming = async () => working || [...flying, ...asked].some(r => !kept.has(r)) || servers.size && [...servers].some(s => !s.last) ||
  (await Promise.all([...pages].map(q => word(q).then(s => s && !/^0,complete$/.test(s) && !(keptFrom.get(q) || '-').startsWith(s.split(',')[0] + ',')).catch(() => true)))).some(Boolean);

/* ---------------------------------------------------------------- the clock goes on */
let turn = Promise.resolve();
/* the pages at rest: what each had done by then (stage.mjs, S.did), and whether the suite did more than read since */
let touched = true, restAt = null, passed = 0;
const did = async () => working || fetching ? null : [version0(), ...await Promise.all([...pages].map(q => said(q, () => window.__stage ? __stage.did() : '', null, 'leaving').catch(() => String(Math.random()))))].join(' | ');
const version0 = () => [questions, pages.size, [...flying, ...asked].filter(r => !kept.has(r)).length, [...servers].filter(s => !s.last).length].join();
/* A page that has just come is STEP old when it is first read: by the computer's time none is there and read within a few
   ms, and what a page still draws by a short timer of its own after its load is there when a suite looks */
let come = false;
async function framed() {
  // (nothing was done to a page since it was last found at rest, and nothing asked: it is at rest)
  if (restActed !== acted || restHeard !== version0() || working) if (await coming()) await rest();
  const ms = come ? STEP : FRAME; come = false; await tick(ms); await rest();
  touched = false; passed = 0; restAt = await did(); restActed = acted; restHeard = version0();
}
let restActed = -1, restHeard = '';
const alone = fn => { const p = turn.then(fn, fn); turn = p.catch(() => {}); return p; };
async function ticked(ms) {
  ms = Math.ceil(ms);                                         // (a server's hour may be a part of a ms: Date.now() is whole)
  gone += ms; steps++; tells();
  if (!dialogs.size) await Promise.all([...contexts].map(c => {
    const p = mine(() => c.clock.runFor(ms)).catch(() => { /* closed, or a page's timer threw: the page says so itself */ });
    return c.pages().some(leaving) ? null : p;                // (one that is leaving takes its steps when it has arrived, or stays)
  }));
  for (;;) {
    const due = [...timers].filter(([, t]) => t.at <= now()).sort((a, b) => a[1].at - b[1].at)[0];
    if (!due) break;
    const [id, t] = due;
    if (t.every) t.at = Math.max(t.at + t.every, now()); else timers.delete(id);
    version++;
    try { typeof t.fn === 'function' ? t.fn(...t.args) : 0; } catch (e) { reportError(e); }
    if (t.every) break;
  }
  await pause(0);
}
const calls = new Set();                                      // what the suite asked of the browser, unanswered
let going = false;
async function go() {
  if (going) return;
  going = true;
  await pause(0);
  while (calls.size || timers.size || asked.size || programs.size) await alone(async () => {
    const was = version;
    // a press, say, is many words with the browser: it is given looks before it is given time
    for (let k = 0; [...calls].some(c => !c.waits) && k < WORDS; k++) { await Promise.all([...pages].map(q => said(q, () => 1, null, 0).catch(() => {}))); if (!pages.size) await pause(1); if (version !== was) return; }
    const l = await rest(was);
    if (!l) return;
    const hours = [...[...timers.values()].map(t => t.at), ...(l.next === null ? [] : [l.next]), ...[...calls].map(c => c.end)].map(h => h - now());
    // to the first hour of anybody's.  A page's is not passed by more than STEP: what it asks then is answered before it goes on
    await tick(Math.max(1, Math.min(STRIDE, Math.max(STEP, l.pageNext), ...hours)));
  }).catch(e => { console.error('FAIL: the clock: ' + (e.stack || e)); Deno.exit(1); });
  going = false;
}

/* ---------------------------------------------------------------- the browser library, at the one place its questions pass */
const LIMIT = /^(goto|reload|goBack|goForward|setContent|waitFor\w+|click|dblclick|tap|dragAndDrop|fill|focus|blur|hover|check|uncheck|selectOption|selectText|setInputFiles|press|type|textContent|innerText|innerHTML|getAttribute|inputValue|is[A-Z]\w+|dispatchEvent|expect|screenshot|scrollIntoViewIfNeeded)$/;
const WAITS = /^(waitForSelector|waitForFunction|waitForElementState)$/, OF_PAGE = /^(Frame|ElementHandle|JSHandle|Page)$/;
const READS = /^(evaluateExpression|evaluateExpressionHandle|evalOnSelector|evalOnSelectorAll|querySelector|querySelectorAll|queryCount|textContent|innerText|innerHTML|inputValue|getAttribute|getPropertyList|boundingBox|title|content|isVisible|isHidden|isChecked|isEnabled|isDisabled|isEditable|jsonValue|contentFrame|ownerFrame|screenshot)$/;
const FREE = /^(waitForEventInfo|setDefault\w*NoReply|updateSubscription|setNetworkInterceptionPatterns|setWebSocketInterceptionPatterns|close|dispose|exposeBinding|addInitScript|bringToFront|setViewportSize|start\w+|stop\w+|newCDPSession|registerLocatorHandler)$/;
let limit = 30000;
const proto = Object.getPrototypeOf(chromium._connection), send = proto.sendMessageToServer, dispatch = proto.dispatch;
const lateError = (ms, method) => { const e = new errors.TimeoutError(`${method}: Timeout ${ms}ms exceeded (of the test's clock).`); return e; };
proto.sendMessageToServer = function (object, method, params, ...more) {
  const type = object._type;
  if (own.getStore() || type === 'LocalUtils' || method === 'waitForEventInfo') return send.call(this, object, method, params, ...more);
  if (/^setDefault(Navigation)?TimeoutNoReply$/.test(method)) { if (params.timeout !== undefined) limit = params.timeout; return send.call(this, object, method, params, ...more); }
  const ms0 = type === 'CDPSession' && method === 'send' ? stillFor(object, params) : 0;          // (the clock stands meanwhile)
  if (ms0) return alone(() => pause(ms0)).then(() => this.sendMessageToServer(object, method, params, ...more));
  if (type === 'Route') { routes.delete(object._guid); version++; }
  if (type === 'Dialog') { dialogs.clear(); version++; }
  if (method === 'waitForTimeout') return new Promise(done => timer(() => done({}), params.timeout, [], false));
  const pageKind = OF_PAGE.test(type) && !FREE.test(method), waits = WAITS.test(method);
  let ms = 0;
  if (OF_PAGE.test(type) && LIMIT.test(method) || type === 'APIRequestContext' && method === 'fetch') { ms = params?.timeout === undefined ? limit : params.timeout; params = {...params, timeout: 0}; }
  version++;
  if (params && params.waitUntil === 'networkidle') params = {...params, waitUntil: 'load'};
  if (OF_PAGE.test(type)) front = pageOf(object) || front;
  const ask = () => {
    const c = {waits, end: ms ? now() + ms : Infinity, method: `${type}.${method}`, goes: /^(goto|reload|goBack|goForward)$/.test(method), page: (pageOf(object) || {})._guid};
    calls.add(c); version++; go();
    const net = type === 'APIRequestContext'; if (net) fetching++;
    const t = real.now(), p = send.call(this, object, method, params, ...more), end = () => { calls.delete(c); version++; if (net) fetching--; const k = cost[waits ? 'waits' : 'calls'] = cost[waits ? 'waits' : 'calls'] || [0, 0]; k[0]++; k[1] += real.now() - t; };
    p.then(end, end);
    if (!ms) return p;
    let id; const late = new Promise((_, no) => { id = timer(() => { calls.delete(c); no(lateError(ms, method)); }, ms, [], false); });
    return Promise.race([p, late]).finally(() => timers.delete(id));
  };
  const reads = READS.test(method);
  if (!reads) { touched = true; acted++; acting++; }
  if (!pageKind || waits) return reads ? ask() : ask().finally(() => { acted++; acting--; });
  // what only reads a page where nothing has moved since it was last at rest gets its answer; the eighth in a row takes a frame
  // with it, or a suite that reads till something comes would wait for ever
  if (reads) return alone(async () => { if (dialogs.size) return; if (!touched && restAt && passed < 8 && await did() === restAt) { passed++; return; } await framed(); }).then(ask);
  return alone(async () => { if (!dialogs.size) await framed(); }).then(ask).finally(() => { touched = true; acted++; acting--; });
};
proto.dispatch = function (m) {
  if (m.method === '__create__' && m.params.type === 'Dialog') { dialogs.add(m.params.guid); version++; dialogTold(); }
  if (m.method === '__dispose__' && (dialogs.delete(m.guid) || routes.delete(m.guid))) version++;
  if (m.method === 'route' && m.params.route) routes.add(m.params.route.guid);
  if (!m.id && m.method && !/^__/.test(m.method)) version++;
  // our own script in a frame that may run none: the browser says so, and it is not the page's doing
  if (m.method === 'console' && m.params && /^Blocked script execution in 'about:(blank|srcdoc)'/.test(m.params.text || '')) return;
  return dispatch.call(this, m);
};
/* "THE NET IS IDLE": the library waits for half a second of the wall's with nothing asked, which a page with a question kept
   open never has.  Here it is known: all that was asked is answered, or is kept by who was asked */
const frameLib = Object.entries(createRequire(import.meta.url).cache).find(([k]) => k.endsWith('/lib/client/frame.js'))[1].exports.Frame.prototype, loadState = frameLib.waitForLoadState;
frameLib.waitForLoadState = async function (state, o) { await loadState.call(this, state === 'networkidle' ? 'load' : state, o); if (state === 'networkidle') await alone(() => rest()); };
/* the limits the library counts by itself (waitForEvent, waitForURL, waitForResponse) */
const lib = Object.entries(createRequire(import.meta.url).cache).find(([k]) => k.endsWith('/lib/client/waiter.js'));
if (!lib) throw Error("under.mjs: the browser library's waiter was not found");
const errors = createRequire(import.meta.url)(lib[0].replace(/waiter\.js$/, 'errors.js'));
lib[1].exports.Waiter.prototype.rejectOnTimeout = function (ms, message) {
  if (!ms) return;
  let id; const p = new Promise((_, no) => { id = timer(() => no(new errors.TimeoutError(message)), ms, [], false); });
  p.catch(() => {});
  this._rejectOn(p, () => timers.delete(id));
};
const kind = Object.getPrototypeOf(chromium), launch = kind.launch, persistent = kind.launchPersistentContext;
const args = o => ({...o, args: [...(o && o.args || []), '--disable-frame-rate-limit', '--disable-gpu-vsync']});
kind.launch = async function (o) {
  const b = await launch.call(this, this.name() === 'chromium' ? args(o) : o), make = b._innerNewContext;
  b._innerNewContext = async function (...a) { return takeIn(await make.apply(this, a)); };
  return b;
};
kind.launchPersistentContext = async function (dir, o) { return takeIn(await persistent.call(this, dir, args(o))); };

if (TELL) globalThis.addEventListener('unload', () => console.log(`the clock went ${(gone / 1000).toFixed(1)} s, in ${((real.now() - BORN) / 1000).toFixed(1)} s, ${steps} steps; ${Object.entries(cost).map(([k, [n, ms]]) => `${k} ${n} times, ${Math.round(ms)} ms`).join('; ')}`));
