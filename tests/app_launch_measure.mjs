// SPDX-License-Identifier: GPL-3.0-or-later
// THE LAUNCH, MEASURED (a0.8.0 U5; the numbers in TODOs/a080-evaluation/app-launch.md).  Not a suite: it checks
// nothing.  The device of tests/lib/applaunch.mjs (the app mode, a device's limits, a phone upright, 390x844) on a
// realistic tree -- the seeded shelf (books, a video, decks, documents), 80 documents more with LaTeX drawings, an
// Italian Words pack, a paired computer and one sync done -- is started again and again: for each page a person lands
// on (the hub, the books' shelf, the Words door, Settings, Devices) once with the WebView's storage empty ("first")
// and once with what the previous launches left in it ("warm").  For each launch: the server's timeline
// (tests/launch_timeline.py: every piece of the start's work with its start, end and CPU), what the page says every
// 250 ms, and a screenshot every 250 ms, under ~/.cache/parseh-tests-tmp/a080-launch/<label>/.
//     deno run --allow-all tests/app_launch_measure.mjs [label]        (under the browser lock, alone)
import { startDevice } from './lib/applaunch.mjs';

const LABEL = Deno.args[0] || 'before';
const OUT = Deno.env.get('HOME') + '/.cache/parseh-tests-tmp/a080-launch/' + LABEL;
const PAGES = (Deno.env.get('LAUNCH_PAGES') || '/,/m/books/,/words/,/m/settings/,/m/settings/devices/').split(',');
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
// A SLOWER DEVICE (docs/responsive.md: 1/10 of this computer stands in for the slowed emulator): LAUNCH_SLOW=N lets the
// device's server run 20 ms in every 20*N (SIGSTOP/SIGCONT), from its spawn, during the measured launches
const SLOW = +(Deno.env.get('LAUNCH_SLOW') || 10);
const DOCS = Deno.env.get('LAUNCH_DOCS') || '300';
const SECONDS = +(Deno.env.get('LAUNCH_SECONDS') || (SLOW > 1 ? 25 : 9));
let paused = false;
const sleep = ms => new Promise(r => setTimeout(r, ms));
await Deno.remove(OUT, {recursive: true}).catch(() => {});
await Deno.mkdir(OUT, {recursive: true});
const TL = OUT + '/timeline.jsonl';
async function py(args) {
  const out = await new Deno.Command(PY, {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
  return new TextDecoder().decode(out.stdout).trim();
}

const dev = await startDevice({tree: 'seeded', partner: true, timeline: TL});
const report = [];
try {
  await py(['tests/app_device.py', 'words-pack', dev.tree + '/corpus/it-en.words.db', '8']);
  await py(['tests/app_device.py', 'latex-docs', dev.tree, DOCS]);
  const paired = await dev.pair();
  if (!paired.body.ok) throw Error('pairing: ' + JSON.stringify(paired.body));
  const before = Date.now() / 1000;
  await dev.devicePost('/settings/api/devices/sync-now', {});
  for (let t = Date.now(); Date.now() - t < 120000; await sleep(500)) {   // the overview asked twice a second, for 2 min at most: a measure, not a check
    const st = (await dev.devicePost('/settings/api/devices/overview')).body.status;
    const ps = Object.values((st && st.partners) || {});
    if (ps.length && ps.every(p => p.state !== 'running' && (p.last_ok || 0) >= before)) break;
  }
  await dev.page.context().close();
  let slowing = SLOW > 1;
  (async () => {
    while (slowing) {
      if (dev.server.proc && !dev.server.exited) { try { Deno.kill(dev.server.proc.pid, 'SIGCONT'); } catch (_) {} }
      await sleep(20);
      if (!slowing) break;
      if (!paused && dev.server.proc && !dev.server.exited) { try { Deno.kill(dev.server.proc.pid, 'SIGSTOP'); } catch (_) {} }
      await sleep(20 * (SLOW - 1));
    }
    if (dev.server.proc) try { Deno.kill(dev.server.proc.pid, 'SIGCONT'); } catch (_) {}
  })();
  dev.stopSlowing = () => { slowing = false; };
  if (SLOW > 1) console.log('the device runs at 1/' + SLOW + ' of this computer\'s speed');

  // what the page says: its text, collapsed, and the marks of something not there yet
  const probe = () => {
    const vis = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
    const text = (document.body ? document.body.innerText : '').replace(/\s+/g, ' ').trim();
    return {ready: document.readyState, len: text.length, text: text.slice(0, 1500),
            placeholders: [...document.querySelectorAll('[data-count-placeholder]')].filter(vis).length,
            busy: [...document.querySelectorAll('[aria-busy="true"], .pending, [data-pending]')].filter(vis).length};
  };
  let warm = null;              // the context the warm launches share (the WebView's storage)
  for (const kind of ['first', 'warm']) {
    if (kind === 'warm') {
      // the WebView as the earlier launches left it: every page opened once, in one context
      warm = await dev.newContext('phone');
      const p = await warm.newPage();
      // each page given 2.5 s to fill the WebView's storage, then 6 s for its last writes: the 'warm' state measured
      for (const path of PAGES) { await p.goto(dev.base + path, {timeout: 60000}); await sleep(2500); }   // the page's storage filled
      await sleep(6000);   // the last page's writes into the storage, before it is closed
      await p.close();
    }
    for (const path of PAGES) {
      const name = kind + '-' + (path.replace(/[^a-z]+/g, '-').replace(/^-|-$/g, '') || 'hub');
      const dir = OUT + '/' + name;
      await Deno.mkdir(dir, {recursive: true});
      paused = true;
      await dev.server.stop();
      paused = false;
      await Deno.writeTextFile(TL, JSON.stringify({what: '=== launch ' + name, t0: Date.now() / 1000}) + '\n', {append: true});
      await dev.server.start();
      const t0 = dev.server.spawnedAt;
      const ready = Date.now() - t0;
      const ctx = kind === 'warm' ? warm : await dev.newContext('phone');
      const page = await ctx.newPage();
      const rows = [];
      const nav = page.goto(dev.base + path, {timeout: 60000}).catch(e => ({error: e.message}));
      let last = '';
      for (let i = 0; (Date.now() - t0) < SECONDS * 1000 + ready; i++) {
        const at = Date.now() - t0;
        const s = await page.evaluate(probe).catch(e => ({error: e.message.slice(0, 80)}));
        await page.screenshot({path: `${dir}/${String(at).padStart(5, '0')}.png`}).catch(() => {});
        const key = JSON.stringify([s.text, s.placeholders, s.busy, s.ready]);
        if (key !== last) { rows.push({at, ...s}); last = key; }
        const wait = 250 - ((Date.now() - t0) - at);
        if (wait > 0) await sleep(wait);
      }
      await nav;
      await page.close();
      if (kind !== 'warm') await ctx.close();
      report.push({name, path, ready, rows});
      await Deno.writeTextFile(dir + '/states.json', JSON.stringify({ready, rows}, null, 1));
      console.log(`${name}: /__ready after ${ready} ms; ${rows.length} states`);
      for (const r of rows) console.log(`   ${String(r.at).padStart(5)} ms  ${r.ready || ''} ph=${r.placeholders} busy=${r.busy}  ${(r.text || r.error || '').slice(0, 160)}`);
    }
  }
  // the last launch's work after the measured seconds: until the start's housekeeping is over
  await sleep(SLOW > 1 ? 60000 : 15000);
} finally {
  if (dev.stopSlowing) dev.stopSlowing();
  await sleep(300);
  await Deno.writeTextFile(OUT + '/report.json', JSON.stringify(report, null, 1));
  await dev.close();
}
console.log('written: ' + OUT);
