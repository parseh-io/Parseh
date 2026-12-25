// SPDX-License-Identifier: GPL-3.0-or-later
// HOW FAST THE DEVICE'S SERVER ANSWERS A TAP WHILE IT WORKS (a0.7.3, the owner's "stuck for minutes").
// The device (tests/lib/applaunch.mjs, app mode, a device's limits) and a computer beside it holding a big shelf
// (tests/latency_harness.py).  During each piece of heavy work the requests a person's taps make are timed --
// first byte and whole answer -- and a request slower than a second gets a stack of every thread of the device's
// server (faulthandler on SIGUSR1, tests/app_device.py thread_dumps) in <run>/threads.txt.
//
// THE RULES IT HOLDS (each a failing check):
//   * a tap's request is answered within 1 s -- idle, while drafts are saved, during a first sync, after it, and
//     at once after a cold start.  The same 1 s under a sync, because a sync runs in its own threads and a tap must
//     never wait behind it (measured on this computer: 150 ms at most during a sync; 860 ms with the server at a
//     sixth of the speed, LAT_SLOW=6);
//   * a page's navigation is loaded within 1 s, idle and during the sync (measured: 260 ms);
//   * no answer pays Nagle's 40 ms (the median idle request under 20 ms);
//   * a page holds fewer than 5 requests open once it has loaded (Chromium gives one host 6 connections: a 6th
//     held one would leave a navigation, or Back's draft save, waiting);
//   * after a cold start whose walk of the shelves takes long (<tree>/walk-delay, a big shelf on a slow device),
//     Settings' summary answers at once saying `pending`, and later with the walk's result;
//   * no request was slow enough for a thread dump.
// Measuring only (no checks): LAT_MEASURE=1, with LAT_SLOW, LAT_BOOKS, LAT_VIDEOS, LAT_FILM_KIB, LAT_KEEP.
import { startDevice } from './lib/applaunch.mjs';
import { check, done } from './lib/check.mjs';

const BOOKS = +(Deno.env.get('LAT_BOOKS') || 60), VIDEOS = +(Deno.env.get('LAT_VIDEOS') || 60);
const FILM_KIB = +(Deno.env.get('LAT_FILM_KIB') || 256);
const MEASURE = !!Deno.env.get('LAT_MEASURE');
const WALK_DELAY = Deno.env.get('LAT_WALK_DELAY') || '0.05';
const OUT = Deno.env.get('LAT_OUT') || (Deno.env.get('HOME') + '/.cache/parseh-tests-tmp/app_latency');
await Deno.mkdir(OUT, {recursive: true});
const threads = OUT + '/threads.txt';
await Deno.writeTextFile(threads, '');
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';

const sleep = ms => new Promise(r => setTimeout(r, ms));
const t0 = performance.now();
const dev = await startDevice({tree: 'empty', partner: true, threads, keep: !!Deno.env.get('LAT_KEEP')});
console.log('run folder:', dev.run);
const started = performance.now() - t0;
const COOKIE = {Cookie: 'parseh_app_key=' + dev.key};
// A SLOWER PROCESSOR, roughly: LAT_SLOW=N lets the device's server run 20 ms in every 20*N (SIGSTOP/SIGCONT), so
// everything it does takes about N times as long, its threads' share of the time among themselves unchanged
const SLOW = +(Deno.env.get('LAT_SLOW') || 1);
let slowing = SLOW > 1;
(async () => { while (slowing) { dev.server.signal('SIGCONT'); await sleep(20); if (!slowing) break;
                                 dev.server.signal('SIGSTOP'); await sleep(20 * (SLOW - 1)); } dev.server.signal('SIGCONT'); })();
if (SLOW > 1) console.log('the device runs at 1/' + SLOW + ' of this computer\'s speed');
const rows = [];
let lastDump = 0, dumps = 0;

async function timed(phase, method, path, body) {
  const t = performance.now();
  let ttfb = null, total = null, status = 0, dumped = false;
  const watch = setTimeout(() => {
    if (performance.now() - lastDump > 3000) {
      lastDump = performance.now(); dumps++; dumped = true;
      Deno.writeTextFileSync(threads, `\n===== ${phase} ${method} ${path} slow (>1 s) at ${new Date().toISOString()}\n`, {append: true});
      dev.server.signal('SIGUSR1');
    }
  }, 1000);
  try {
    const r = await fetch(dev.base + path, {method, headers: {...COOKIE, 'Content-Type': 'application/json'},
                                            body: body == null ? undefined : JSON.stringify(body),
                                            signal: AbortSignal.timeout(300000)});
    ttfb = performance.now() - t;
    status = r.status;
    await r.arrayBuffer();
    total = performance.now() - t;
  } catch (e) { total = performance.now() - t; status = 'error ' + e.name; }
  clearTimeout(watch);
  const row = {phase, method, path, status, ttfb: ttfb && Math.round(ttfb), total: Math.round(total), dumped};
  rows.push(row);
  if (total > 1000) console.log('  SLOW', JSON.stringify(row));
  return row;
}
// the requests a person's taps make, one after another as taps are
const TAPS = [['GET', '/m/books/'], ['GET', '/m/videos/'], ['GET', '/m/decks/add/'], ['GET', '/m/settings/'],
              ['PUT', '/__drafts/latency-probe', {value: {text: 'x'}}], ['GET', '/__activity'], ['GET', '/__work']];
async function round(phase) { for (const [m, p, b] of TAPS) await timed(phase, m, p, b); }
function summary(phase) {
  const mine = rows.filter(r => r.phase === phase);
  const by = {};
  for (const r of mine) (by[r.method + ' ' + r.path] ||= []).push(r.total);
  const out = {};
  for (const [k, v] of Object.entries(by)) {
    v.sort((a, b) => a - b);
    out[k] = {n: v.length, median: v[Math.floor(v.length / 2)], p90: v[Math.floor(v.length * .9)], max: v[v.length - 1]};
  }
  console.log(phase + ':', JSON.stringify(out, null, 1));
  return out;
}
// THE PAGES' OWN REQUESTS: what each page holds open (Chromium gives 6 connections to one host; a 7th request,
// a navigation included, waits for one to end)
const inflight = new Map();
function track(page) {
  page.on('request', r => inflight.set(r, performance.now()));
  page.on('requestfinished', r => inflight.delete(r));
  page.on('requestfailed', r => inflight.delete(r));
}
function held(ms = 2000) {
  const now = performance.now();
  return [...inflight].filter(([, t]) => now - t > ms).map(([r, t]) => r.url().replace(dev.base, '') + ' ' + Math.round((now - t) / 1000) + 's');
}
async function navigate(phase, path) {
  // what the page being left holds open, a few seconds after it opened (the navigation then cancels it)
  const before = inflight.size, longs = held();
  inflight.clear();
  const t = performance.now();
  const watch = setTimeout(() => { if (performance.now() - lastDump > 3000) { lastDump = performance.now(); dumps++;
    Deno.writeTextFileSync(threads, `\n===== ${phase} navigate ${path} slow (>1 s)\n`, {append: true}); dev.server.signal('SIGUSR1'); } }, 1000);
  let commit = null, load = null, err = '';
  try {
    await dev.page.goto(dev.base + path, {waitUntil: 'commit', timeout: 300000});
    commit = performance.now() - t;
    await dev.page.waitForLoadState('load', {timeout: 300000});
    load = performance.now() - t;
  } catch (e) { err = e.message.split('\n')[0]; }
  clearTimeout(watch);
  const row = {phase, method: 'NAV', path, status: err || 'ok', ttfb: commit && Math.round(commit), total: Math.round(load || performance.now() - t),
               inflightBefore: before, held: longs};
  rows.push(row);
  if (row.total > 1000 || longs.length) console.log('  NAV', JSON.stringify(row));
  return row;
}
const NAVS = ['/m/books/', '/m/decks/add/', '/m/settings/', '/m/videos/', '/'];
// a person's pace between pages: 2.5 s on each, what the page then holds open is what `held()` measures
async function browse(phase) { for (const p of NAVS) { await navigate(phase, p); await sleep(2500); } }
async function state() {
  const r = await fetch(dev.base + '/__work', {headers: COOKIE});
  return r.ok ? r.json() : null;
}

try {
  console.log('device started (spawn to /__ready) in', Math.round(started), 'ms');
  await timed('cold', 'GET', '/m/books/');
  track(dev.page);
  await browse('idle');
  for (let i = 0; i < 3; i++) await round('idle');
  summary('idle');

  // DRAFTS AS A BUSY DEVICE HOLDS THEM: forty pages' drafts of 200 KiB each (kept in the one index file) and two
  // video adds with a prompt and its answers (3 MiB each, kept in files of their own); then the save a page makes
  // at each pause in typing, and the one Back waits for
  if (!Deno.env.get('LAT_SKIP_DRAFTS')) {
    const pad = n => 'x'.repeat(n);
    for (let i = 0; i < 40; i++) await timed('drafts-fill', 'PUT', '/__drafts/fill-' + i, {value: {text: pad(200 * 1024)}});
    for (let i = 0; i < 2; i++) await timed('drafts-fill', 'PUT', '/__drafts/addup:video-' + i, {value: {prompt: pad(3 << 20)}});
    for (let i = 0; i < 10; i++) {
      await timed('drafts', 'PUT', '/__drafts/latency-probe', {value: {text: 'typed ' + i}});
      await timed('drafts', 'PUT', '/__drafts/addup:video-0', {value: {prompt: pad(3 << 20), n: i}});
      await timed('drafts', 'GET', '/__drafts/latency-probe');
    }
    summary('drafts-fill');
    summary('drafts');
  }

  // the computer's big shelf, then the first sync
  const seeded = new Deno.Command(PY, {args: ['tests/latency_harness.py', 'seed', dev.run + '/partner/root',
                                              String(BOOKS), String(VIDEOS), String(FILM_KIB)]}).outputSync();
  console.log('the computer holds:', new TextDecoder().decode(seeded.stdout).trim(), new TextDecoder().decode(seeded.stderr).trim());
  const paired = await dev.pair();
  console.log('paired:', paired.status);
  await dev.devicePost('/settings/api/devices/sync-now', {});
  const syncT = performance.now();
  let lastSaid = 0;
  for (;;) {
    await round('sync');
    await browse('sync');
    const s = await state();
    const running = !s || s.busy;
    if (performance.now() - lastSaid > 30000) { lastSaid = performance.now();
      console.log('  sync state at', Math.round((performance.now() - syncT) / 1000), 's:', JSON.stringify(s && s.work).slice(0, 600)); }
    if (!running && performance.now() - syncT > 5000) {
      console.log('sync ended after', Math.round((performance.now() - syncT) / 1000), 's:', JSON.stringify(s.last).slice(0, 600));
      break;
    }
    if (performance.now() - syncT > +(Deno.env.get('LAT_SYNC_MAX') || 900000)) { console.log('sync still running after 15 min'); break; }
    await sleep(300);
  }
  summary('sync');
  for (let i = 0; i < 3; i++) await round('after');
  summary('after');

  // A COLD START WITH THE SHELF ON THE DEVICE: the process killed as Android does, started again, and at once the
  // pages and what they ask for (the hub's counts, Settings' summary, the shelves' "on <computer>" cards)
  let pendingFirst = null, pendingLater = null;
  if (!Deno.env.get('LAT_SKIP_RESTART')) {
    await dev.server.stop('SIGKILL');
    if (!MEASURE) await Deno.writeTextFile(dev.tree + '/walk-delay', WALK_DELAY);
    const r0 = performance.now();
    await dev.server.start();
    console.log('restart: spawn to /__ready', Math.round(performance.now() - r0), 'ms');
    if (!MEASURE) {
      // Settings' summary while the walk runs: at once, and saying so; then, the walk over, without
      const t = performance.now();
      const first = await (await fetch(dev.base + '/m/settings/api/summary', {headers: COOKIE})).json();
      pendingFirst = {ms: Math.round(performance.now() - t), pending: first.pending, backup: !!first.backup};
      for (let i = 0; i < 240; i++) {
        const later = await (await fetch(dev.base + '/m/settings/api/summary', {headers: COOKIE})).json();
        if (!later.pending) { pendingLater = {after: Math.round(performance.now() - t), backup: !!later.backup}; break; }
        await sleep(500);   // the summary asked twice a second (2 min at most): when the walk ends is the measure
      }
      console.log('summary during the walk:', JSON.stringify(pendingFirst), 'after it:', JSON.stringify(pendingLater));
      await Deno.remove(dev.tree + '/walk-delay').catch(() => {});
    }
    const ASKS = [['GET', '/'], ['GET', '/m/settings/api/summary'], ['GET', '/m/holds/api/elsewhere'],
                  ['GET', '/m/settings/api/sizes'], ['GET', '/m/books/'], ['GET', '/m/settings/']];
    await Promise.all(ASKS.map(([m, p]) => timed('restart', m, p)));
    for (const p of NAVS) await navigate('restart', p);
    for (let i = 0; i < 3; i++) { await Promise.all(ASKS.map(([m, p]) => timed('restart-later', m, p))); await sleep(1000); }   // three rounds a second apart: 'later' after the start
    summary('restart');
    summary('restart-later');
  }
  console.log('thread dumps taken:', dumps, '->', threads);
  await Deno.writeTextFile(OUT + '/rows.json', JSON.stringify(rows, null, 0));
  if (!MEASURE) {
    for (const phase of ['idle', 'drafts', 'sync', 'after', 'restart', 'restart-later']) {
      const taps = rows.filter(r => r.phase === phase && r.method !== 'NAV');
      const slow = taps.filter(r => r.total > 1000 || !(r.status >= 200 && r.status < 400));
      check(taps.length && !slow.length, `${phase}: every request answered within 1 s (${taps.length})`, slow.slice(0, 5));
      const navs = rows.filter(r => r.phase === phase && r.method === 'NAV');
      if (navs.length) {
        const slowN = navs.filter(r => r.total > 1000 || r.status !== 'ok');
        check(!slowN.length, `${phase}: every page loaded within 1 s (${navs.length})`, slowN.slice(0, 5));
        const greedy = navs.filter(r => r.held.length >= 5);
        check(!greedy.length, `${phase}: no page holds 5 requests open`, greedy.slice(0, 3));
      }
    }
    const idle = rows.filter(r => r.phase === 'idle' && r.method !== 'NAV').map(r => r.total).sort((a, b) => a - b);
    check(idle[Math.floor(idle.length / 2)] < 20, 'no answer waits for Nagle: the median idle request under 20 ms', idle);
    check(pendingFirst && pendingFirst.ms < 1000 && pendingFirst.pending === true && pendingFirst.backup,
          'during the start\'s walk, Settings\' summary answers within 1 s and says it is pending', pendingFirst);
    check(pendingLater && pendingLater.backup, 'once the walk is over, the summary answers without pending', pendingLater);
    check(dumps === 0, 'no request was slow enough for a thread dump', threads);
  }
} finally {
  slowing = false;
  await sleep(50);
  dev.server.signal('SIGCONT');
  await dev.close();
}
if (!MEASURE) done();      // measuring only: no checks, the numbers are the output
