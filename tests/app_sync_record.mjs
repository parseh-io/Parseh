// SPDX-License-Identifier: GPL-3.0-or-later
/* ONE RECORD FROM A SYNC'S START TO ITS END (a0.7.5, P1; docs/app.md, docs/sync.md "The session").
   A device (app mode) and a computer beside it (tests/lib/applaunch.mjs), every /__work answer of both written down
   (tests/lib/workrecord.mjs: a snapshot every 0.2 s and the long poll, as the shell has them):

   (a) PAIRING AND THE FIRST SYNC: the pairing alone starts the sync -- nobody presses "Sync now" -- and both
       sides are busy from it to its end with one record each, the same id on both;
   (b) KILLED IN THE MIDDLE OF ITS WRITE: the device's server is SIGKILLed while it writes the second book (its
       journal on disk, tests/applyhold.py) and started again: the start's recovery is "recovering" in /__work from
       the first answer (before the server could answer anything else it says it), the sync goes on in the SAME
       record (its id kept across the kill), and the computer's record of it never lapses.
   From the first busy answer to the end: exactly one busy -> idle, at the end, on each side; one id. */
import { startDevice } from './lib/applaunch.mjs';
import { recordWork, analyse, said } from './lib/workrecord.mjs';

const MiB = 1 << 20;
Deno.env.set('SYNC_APPLY_HOLD', '1');
const dev = await startDevice({tree: 'empty', partner: true, keep: !!Deno.env.get('KEEP_RUN')});
function check(value, words) { if (!value) throw Error(words); console.log('ok - ' + words); }
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function disk(path, seconds = 150) {
  for (let i = 0; i < seconds * 5; i++) {
    try { return await Deno.readFile(path); } catch (e) { if (!(e instanceof Deno.errors.NotFound)) throw e; }
    await sleep(200);
  }
  throw Error('Timed out waiting for ' + path);
}
async function idleFor(rec, ms) {
  // idle in every answer of the last `ms`, and at least one answer in them
  for (let i = 0; i < 600; i++) {
    const lines = (await rec.lines()).filter(x => !('error' in x));
    const now = Date.now() / 1000, recent = lines.filter(x => x.t > now - ms / 1000);
    if (recent.length > 3 && recent.every(x => !x.busy) && lines.some(x => x.busy)) return;
    await sleep(500);
  }
  throw Error('never idle for ' + ms + ' ms: ' + rec.out);
}

let recD, recP;
try {
  const pc = dev.run + '/partner/root/books/english/', here = dev.tree + '/root/books/english/';
  for (const [slug, title] of [['a-short', 'A Short Book'], ['z-long', 'A Book Far Away']]) {
    await Deno.mkdir(pc + slug, {recursive: true});
    await Deno.writeTextFile(pc + slug + '/book.json', JSON.stringify({title, language: 'en'}));
    await Deno.writeTextFile(pc + slug + '/main.tex', 'The source of ' + title);
  }
  const file = new Uint8Array(3 * MiB).fill(98);
  await Deno.writeFile(pc + 'z-long/source.txt', file);
  // the device's write of the second book is held (its journal written), and the recovery after the kill is slow
  await Deno.writeTextFile(dev.tree + '/hold-apply', 'z-long');
  await Deno.writeTextFile(dev.tree + '/recover-delay', '4');

  recD = await recordWork(dev.base, dev.run + '/device-work.jsonl', {key: dev.key});
  recP = await recordWork('https://127.0.0.1:' + dev.partnerPort, dev.run + '/partner-work.jsonl', {devices: true});
  // the start's own work (a0.7.5 P2: "Getting the studio ready", "Clearing what an earlier transcription left") is
  // the device's to say, and under load it lasts beyond a fixed wait: its end is waited for, as a state -- idle in
  // every answer of a whole second -- and then no sync has shown yet (a0.8.0: it was a 1.5 s sleep, red 1 run in 5)
  const sync = x => x.work.some(w => w.what === 'sync');
  let quiet = false;
  for (let i = 0; i < 300 && !quiet; i++) {
    const lines = (await recD.lines()).filter(x => !('error' in x)), now = Date.now() / 1000;
    const recent = lines.filter(x => x.t > now - 1);
    quiet = recent.length > 3 && recent.every(x => !x.busy);
    if (!quiet) await sleep(200);
  }
  const early = await recD.lines();
  check(quiet && !early.some(x => !('error' in x) && sync(x)), 'The device is idle before the pairing, and no sync showed');

  // (a) the pairing alone starts the first sync
  await dev.open('/');
  check((await dev.pair()).body.ok, 'Paired the two temporary installs (nobody presses Sync now)');
  const pairedAt = Date.now() / 1000;
  await disk(here + 'a-short/main.tex');
  const firstBusy = (await recD.lines()).find(x => !('error' in x) && x.busy && sync(x));
  check(firstBusy && firstBusy.t - pairedAt < 1.5,
        'The device says the sync within 1.5 s of the pairing (not at the scheduler\'s next look): ' +
        (firstBusy ? (firstBusy.t - pairedAt).toFixed(2) + ' s' : 'never'));
  // (b) killed in the middle of the second book's write
  await disk(dev.tree + '/apply-held');
  const before = analyse(await recD.lines());
  check(before.ids.length === 1, 'One record on the device before the kill: ' + JSON.stringify(before.ids));
  await dev.killBySystem();
  // the recovery said from the server's first answers after the start
  // the recorder asks every 200 ms: a page that reopens quickly can come back before its first ask of the new
  // server, so the lines are read until that answer is in (5 s at most), not once
  let firstAfter;
  for (const until = Date.now() + 5000; !firstAfter && Date.now() < until; await sleep(200)) {
    const back = (await recD.lines()).filter(x => !('error' in x) && x.t > (Date.now() / 1000) - 60);
    firstAfter = back.find(x => x.t > before.busyFirst && x.work.some(w => w.phase === 'recovering'));
  }
  check(firstAfter, 'The start\'s recovery is in /__work ("recovering")');
  const file2 = await disk(here + 'z-long/source.txt');
  check(file2.length === file.length && file2.every(b => b === 98), 'The book cut in its write is whole after the start');
  await idleFor(recD, 6000);
  await idleFor(recP, 6000);
  const d = analyse(await recD.stop()), p = analyse(await recP.stop());
  recD = recP = null;
  console.log(said('device', d));
  console.log(said('computer', p));
  check(d.idleAfter.length === 1 && !d.endBusy, 'The device went idle once, at the end: ' + d.idleAfter.length);
  check(p.idleAfter.length === 1 && !p.endBusy, 'The computer went idle once, at the end: ' + p.idleAfter.length);
  check(d.ids.length === 1, 'The device\'s record kept one id through the pairing, the kill and the recovery: ' +
        JSON.stringify(d.ids));
  check(p.ids.length === 1 && p.ids[0] === d.ids[0], 'The computer\'s record has that same id: ' + JSON.stringify(p.ids));
  check(d.phases.includes('recovering') && p.phases.includes('recovering'),
        'Both say "recovering" while the cut write is finished');
  check(d.errors > 0, 'The device was down for a while (the kill): ' + d.errors + ' failed asks');
} finally {
  for (const r of [recD, recP]) if (r) await r.stop().catch(() => {});
  await dev.close();
}
console.log('Pairing, first sync and recovery after a kill: one record each side, idle once: passed');
