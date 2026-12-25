// SPDX-License-Identifier: GPL-3.0-or-later
// A TAP AT LAUNCH, MEASURED (a0.8.0 U5, the owner: "at launch I could not even open the books door, everything was
// unresponsive").  Not a suite: it checks nothing; the numbers are in TODOs/a080-evaluation/app-launch.md.
//
// The device of tests/lib/applaunch.mjs (the app mode and its key cookie, a device's limits, a phone upright) with a shelf
// the size of the owner's (tests/app_device.py owner-shelf: 6 books with 820 MB of narration, 27 videos, 172 documents,
// 3 decks of 3440 exercises), paired with a computer and synced once.  Then, at each speed (this computer's, and 1/N
// of it: DOORS_SLOW, default 10), for each thing a person taps first, the device is started again and, as soon as it
// answers /__ready, the hub is opened and the door tapped -- or a book or a video opened -- and timed until its list
// or its text shows.  Meanwhile a small request (a script the pages share) is asked every 200 ms, to see how long a
// request waits behind the launch's work, and every thread's stack is written down 2, 5 and 10 s after the bind
// (tests/app_device.py thread_dumps).  Out: ~/.cache/parseh-tests-tmp/a080-launch/doors-<label>/.
//     deno run --allow-all tests/app_doors_measure.mjs [label]       (alone: suite-run.sh --alone)
import { startDevice } from './lib/applaunch.mjs';

const LABEL = Deno.args[0] || 'before';
const OUT = Deno.env.get('HOME') + '/.cache/parseh-tests-tmp/a080-launch/doors-' + LABEL;
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const SLOW = +(Deno.env.get('DOORS_SLOW') || 10);
const SCALE = Deno.env.get('DOORS_SCALE') || '1';
const SPEEDS = (Deno.env.get('DOORS_SPEEDS') || ('1,' + SLOW)).split(',').map(Number);
const ONLY = Deno.env.get('DOORS_ONLY');
const sleep = ms => new Promise(r => setTimeout(r, ms));
await Deno.remove(OUT, {recursive: true}).catch(() => {});
await Deno.mkdir(OUT, {recursive: true});
const TL = OUT + '/timeline.jsonl', THREADS = OUT + '/threads.txt';
async function py(args) {
  const out = await new Deno.Command(PY, {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
  return new TextDecoder().decode(out.stdout).trim();
}
// what is tapped, and what says it answered: the list's own words (the owner-shelf's titles) or a reader's words
const TARGETS = [
  {name: 'books door', door: '/books/', shown: () => /\(owner 0\)/.test((document.body ? document.body.innerText : ''))},
  {name: 'videos door', door: '/youtube/', shown: () => /Channel 0|Owner video/.test((document.body ? document.body.innerText : ''))},
  {name: 'decks door', door: '/exercises/', shown: () => /Owner deck 0/.test((document.body ? document.body.innerText : ''))},
  {name: 'a book', go: '/books/english/owner-0/reader/', shown: () => document.querySelectorAll('.wd').length > 0},
  {name: 'a video', go: '/youtube/v/owner-video-00/', shown: () => /Owner video 0/.test((document.body ? document.body.innerText : '')) &&
                                                               !!document.querySelector('video, iframe, [data-yt]')},
];
const TAPPED = TARGETS.filter(t => !ONLY || ONLY.split(',').includes(t.name));

const DUMPS = Deno.env.get('DOORS_DUMPS') !== '0';
const dev = await startDevice({tree: 'seeded', partner: true, timeline: TL, threads: THREADS,
                               keep: !!Deno.env.get('DOORS_KEEP')});
console.log('run folder: ' + dev.run);
const COOKIE = {Cookie: 'parseh_app_key=' + dev.key};
const report = [];
let paused = false, slowing = 0;
try {
  console.log('the shelf:', await py(['tests/app_device.py', 'owner-shelf', dev.tree, SCALE]));
  const paired = await dev.pair();
  if (!paired.body.ok) throw Error('pairing: ' + JSON.stringify(paired.body));
  const before = Date.now() / 1000;
  await dev.devicePost('/settings/api/devices/sync-now', {});
  for (let t = Date.now(); Date.now() - t < 1800000; await sleep(1000)) {   // the sync's state asked once a second, up to 30 min
    const st = (await dev.devicePost('/settings/api/devices/overview')).body.status;
    const ps = Object.values((st && st.partners) || {});
    if (ps.length && ps.every(p => p.state !== 'running' && (p.last_ok || 0) >= before)) break;
  }
  console.log('paired and synced once in ' + Math.round(Date.now() / 1000 - before) + ' s');
  // a device used before: every door and the book and the video opened once, as the owner had (what the pages last
  // knew is then there, as on his device)
  for (const T of TARGETS) {
    const p = await dev.page.context().newPage();
    await p.goto(dev.base + (T.go || {'/books/': '/m/books/', '/youtube/': '/m/videos/'}[T.door] || T.door), {timeout: 120000});
    await p.waitForFunction(T.shown, null, {timeout: 120000, polling: 100});
    await sleep(1000);   // a measurement's set-up: the page left open a second to keep what it last knew, as on his device
    await p.close();
  }
  await dev.page.context().close();
  // the slower device: the server runs 20 ms in every 20*N, from its spawn
  (async () => {
    for (;;) {
      if (slowing === -1) break;
      if (slowing > 1 && dev.server.proc && !dev.server.exited) {
        try { Deno.kill(dev.server.proc.pid, 'SIGCONT'); } catch (_) {}
        await sleep(20);
        if (!paused && slowing > 1) try { Deno.kill(dev.server.proc.pid, 'SIGSTOP'); } catch (_) {}
        await sleep(20 * (slowing - 1));
      } else await sleep(20);
    }
  })();
  for (const speed of SPEEDS) {
    for (const T of TAPPED) {
      const name = (speed > 1 ? 'slow' + speed : 'full') + ' ' + T.name;
      paused = true;
      slowing = 0;
      await dev.server.stop();
      paused = false;
      await Deno.writeTextFile(TL, JSON.stringify({what: '=== launch ' + name, t0: Date.now() / 1000}) + '\n', {append: true});
      await Deno.writeTextFile(THREADS, '\n=== launch ' + name + '\n', {append: true});
      const startP = dev.server.start();
      slowing = speed;
      await startP;
      const spawned = dev.server.spawnedAt, bound = Date.now();
      // the small request, every 200 ms: how long one waits
      const small = [];
      let probing = true;
      const prober = (async () => {
        while (probing) {
          const at = Date.now();
          try {
            const r = await fetch(dev.base + '/lib/langs.css?' + at, {headers: COOKIE});
            const first = Date.now();
            await r.arrayBuffer();
            small.push({at: at - bound, first: first - at, all: Date.now() - at});
          } catch (e) { small.push({at: at - bound, error: String(e).slice(0, 80)}); }
          await sleep(200);
        }
      })();
      const dumps = (DUMPS ? [2000, 5000, 10000] : []).map(ms => setTimeout(() => { try { Deno.kill(dev.server.proc.pid, 'SIGUSR1'); } catch (_) {} }, ms));
      const ctx = await dev.newContext('phone');
      const page = await ctx.newPage();
      const row = {name, speed, ready: bound - spawned};
      try {
        if (T.door) {
          await page.goto(dev.base + '/', {waitUntil: 'domcontentloaded', timeout: 120000});
          row.hub = Date.now() - bound;
          const door = page.locator('a.m-door[href="' + T.door + '"]').first();
          await door.waitFor({timeout: 120000});
          row.tapped = Date.now() - bound;
          await door.click({noWaitAfter: true, timeout: 120000});
        } else {
          row.tapped = Date.now() - bound;
          await page.goto(dev.base + T.go, {waitUntil: 'commit', timeout: 120000});
        }
        await page.waitForFunction(T.shown, null, {timeout: 180000, polling: 50});
        row.shown = Date.now() - bound;
        row.answer = row.shown - row.tapped;
      } catch (e) { row.error = String(e.message || e).slice(0, 200); }
      dumps.forEach(clearTimeout);
      probing = false;
      await prober;
      const waits = small.filter(s => s.first != null).map(s => s.first);
      row.small = {n: small.length, max: Math.max(0, ...waits), over1s: waits.filter(w => w > 1000).length,
                   median: waits.sort((a, b) => a - b)[Math.floor(waits.length / 2)] || 0};
      await page.screenshot({path: OUT + '/' + name.replace(/ /g, '-') + '.png'}).catch(() => {});
      await ctx.close();
      report.push({...row, smallRows: small});
      console.log(`${name}: ready ${row.ready} ms after the spawn; tapped +${row.tapped} ms after it; shown +${row.shown} ms` +
                  ` (answer ${row.answer} ms)${row.error ? ' ERROR ' + row.error : ''}; a small request waited` +
                  ` median ${row.small.median} ms, max ${row.small.max} ms, ${row.small.over1s} over 1 s`);
      await Deno.writeTextFile(OUT + '/report.json', JSON.stringify(report, null, 1));
    }
    // THROUGH THE WHOLE LAUNCH: one launch, and every target opened again and again until its work is over (each in a
    // page of its own, by its address: the door's page itself), to see a tap answered -- or not -- while the
    // launch's sync, the studio's start-up and the tidying run
    if (Deno.env.get('DOORS_THROUGH') !== '0') {
      const name = (speed > 1 ? 'slow' + speed : 'full') + ' through';
      paused = true; slowing = 0;
      await dev.server.stop();
      paused = false;
      await Deno.writeTextFile(TL, JSON.stringify({what: '=== launch ' + name, t0: Date.now() / 1000}) + '\n', {append: true});
      await Deno.writeTextFile(THREADS, '\n=== launch ' + name + '\n', {append: true});
      const startP = dev.server.start();
      slowing = speed;
      await startP;
      const bound = Date.now();
      const LAST = +(Deno.env.get('DOORS_THROUGH_S') || (speed > 1 ? 60 : 12)) * 1000;
      const ADDR = {'books door': '/m/books/', 'videos door': '/m/videos/', 'decks door': '/exercises/',
                    'a book': '/books/english/owner-0/reader/', 'a video': '/youtube/v/owner-video-00/'};
      const ctx = await dev.newContext('phone');
      const rows = [];
      let slowSeen = 0;
      while (Date.now() - bound < LAST) {
        for (const T of TARGETS) {
          const page = await ctx.newPage();
          const at = Date.now();
          const dump = setTimeout(() => { slowSeen++; if (DUMPS && slowSeen <= 6) try { Deno.kill(dev.server.proc.pid, 'SIGUSR1'); } catch (_) {} }, 1500);
          let ms = null, error;
          try {
            await page.goto(dev.base + ADDR[T.name], {waitUntil: 'commit', timeout: 120000});
            await page.waitForFunction(T.shown, null, {timeout: 120000, polling: 50});
            ms = Date.now() - at;
          } catch (e) { error = String(e.message || e).slice(0, 120); }
          clearTimeout(dump);
          rows.push({target: T.name, at: at - bound, ms, error});
          console.log(`   ${name}: +${String(at - bound).padStart(6)} ms  ${T.name.padEnd(12)} ${ms === null ? 'ERROR ' + error : ms + ' ms'}`);
          await page.close();
        }
      }
      await ctx.close();
      report.push({name, speed, through: rows});
      await Deno.writeTextFile(OUT + '/report.json', JSON.stringify(report, null, 1));
    }
  }
} finally {
  slowing = -1;
  await sleep(100);
  if (dev.server.proc) try { Deno.kill(dev.server.proc.pid, 'SIGCONT'); } catch (_) {}
  await Deno.writeTextFile(OUT + '/report.json', JSON.stringify(report, null, 1));
  await dev.close();
}
console.log('written: ' + OUT);
