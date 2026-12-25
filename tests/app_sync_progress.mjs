// SPDX-License-Identifier: GPL-3.0-or-later
import { startDevice } from './lib/applaunch.mjs';
import { recordWork, analyse, said } from './lib/workrecord.mjs';
const MiB = 1 << 20;
Deno.env.set('TEST_SYNC_PAUSE', '1');
const dev = await startDevice({tree: 'empty', partner: true, keep: !!Deno.env.get('KEEP_RUN')});
// every check counted, and the count said at the end as the other suites say it (a0.7.5: it printed none); the first
// failure still ends the run, since the checks after it follow from it
const tally = {passed: 0, failed: 0};
function check(value, words) {
  if (!value) { tally.failed++; console.log('FAIL ' + words); throw Error(words); }
  tally.passed++; console.log('  ok   ' + words);
}
let recD = null, recP = null;
async function disk(path) {
  for (let i = 0; i < 750; i++) {
    try { return await Deno.readFile(path); } catch (e) { if (!(e instanceof Deno.errors.NotFound)) throw e; }
    await new Promise(r => setTimeout(r, 200));
  }
  throw Error('Timed out waiting for ' + path);
}
try {
  const pc = dev.run + '/partner/root/books/english/', here = dev.tree + '/root/books/english/';
  const target = 'A Book Far Away';
  for (const [slug,title] of [['a-short','A Short Book'], ['z-long',target]]) {
    await Deno.mkdir(pc + slug, {recursive: true});
    await Deno.writeTextFile(pc + slug + '/book.json', JSON.stringify({title, language: 'en'}));
    await Deno.writeTextFile(pc + slug + '/main.tex', 'The source of ' + title);
  }
  const file = new Uint8Array(4 * MiB).fill(97);
  await Deno.writeFile(pc + 'z-long/source.txt', file);
  const ctx = await dev.browser.newContext({ignoreHTTPSErrors:true});
  const desk = await ctx.newPage();
  await desk.goto('http://localhost:' + dev.partnerPort + '/settings/devices/');
  // a0.7.5 (P1): every /__work answer of both sides written down, as the shell reads them (snapshot and long poll)
  recD = await recordWork(dev.base, dev.run + '/device-work.jsonl', {key: dev.key});
  recP = await recordWork('https://127.0.0.1:' + dev.partnerPort, dev.run + '/partner-work.jsonl', {devices: true});
  await dev.open('/');
  await dev.page.evaluate(() => { window.__wants = [];
    window.addEventListener('parseh:wants-notifications', e => window.__wants.push(e.detail)); });
  check((await dev.pair()).body.ok, "Paired the two temporary installs");
  await dev.devicePost("/settings/api/devices/sync-now", {});
  await disk(dev.tree + '/pause-' + MiB);
  await disk(here + 'a-short/main.tex');
  const line = p => p.locator('[data-sync-progress]:visible').filter({hasText: target}).first();
  await line(dev.page).waitFor();
  console.log('hub:', await line(dev.page).innerText());
  const wants = await dev.page.evaluate(() => window.__wants);
  check(wants.length === 1 && wants[0].reason === 'sync' && /notification/.test(wants[0].text),
        'The first sync tells the shell, once, that notifications start to matter: ' + JSON.stringify(wants));
  // the bar never shows more than the bytes committed: the first frame (item 2 of 2, no bytes yet) is 1 of 2, not full
  check(await line(dev.page).getByRole('progressbar').evaluate(b => b.value / b.max <= 0.5),
        'The bar is not full for a book that has only begun');
  await dev.page.waitForFunction(() => [...document.querySelectorAll('[data-sync-progress] progress')]
    .some(b => b.value === 1048576 && b.max === 4194304), null, {timeout: 10000}).catch(() => {});
  check(await line(dev.page).getByRole('progressbar').evaluate(b => b.value === 1048576 && b.max === 4194304),
        'Hub names the receiving book and measures its committed bytes');
  await desk.reload();
  await line(desk).waitFor();
  console.log('desktop:', await line(desk).innerText());
  await dev.open('/m/settings/devices/');
  await line(dev.page).waitFor();
  console.log('device Settings:', await line(dev.page).innerText());
  check(dev.calls.some(c => c.method === 'busy' && c.args.includes(target)), 'Busy bridge received the book title');
  await dev.killBySystem();
  await disk(dev.tree + '/pause-' + (2 * MiB));
  await dev.page.getByText(/Resuming where it stopped.*A Book Far Away/).first().waitFor();
  console.log('restarted:', await line(dev.page).innerText());
  const resumedAt = dev.calls.length;
  await dev.open('/');
  await line(dev.page).waitFor();
  await Deno.writeTextFile(dev.tree + '/continue', 'yes');
  const result = await disk(here + 'z-long/source.txt');
  check(result.length === file.length && result.every(b => b === 97), 'The received file is byte-for-byte identical');
  const requests = (await Deno.readTextFile(dev.tree + '/requests.jsonl')).trim().split('\n').map(s => JSON.parse(s));
  const sha = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', file)), x => x.toString(16).padStart(2,'0')).join('');
  const offsets = requests.filter(([op,o]) => op === 'sync.blob' && o.sha === sha).map(([,o]) => o.offset);
  check(JSON.stringify(offsets) === JSON.stringify([0, MiB, 2*MiB, 3*MiB]), 'Committed chunk offsets sent once: ' + offsets);
  // asked alone (sync.unit) or in a batch (sync.units, a0.8.0): one request in all, across both processes
  const asks = uid => requests.filter(([op,o]) => (op === 'sync.unit' && o.unit === uid) ||
                                                 (op === 'sync.units' && (o.units || []).includes(uid))).length;
  check(asks('book:english/z-long') >= 1, 'The trace sees the books asked for: ' + asks('book:english/z-long'));
  check(asks('book:english/a-short') === 1,
    'The completed book was requested exactly once across both processes: ' + asks('book:english/a-short'));
  await dev.page.waitForFunction(async () => !(await (await fetch('/__work')).json()).busy);
  await dev.page.waitForFunction(() => !document.querySelector('[data-sync-progress]:not([hidden]) progress:not([hidden])'));
  const summary = dev.page.locator('[data-sync-progress]:visible').filter({hasText: /received|sent/});
  await summary.waitFor();
  console.log('hub after completion:', await summary.innerText());
  check(dev.calls.filter(c => c.method === 'idle').length > 0, 'Shell received idle');
  // The device's sync is its pull and then its send: the shell is never told idle between the two.  The sync's own
  // signals are judged: the start's steps after the bind (a0.7.5 P2: "Getting the studio ready" ...) and the start's
  // tidying (a0.7.3 P4, put after the syncs in a0.8.0) are work of their own, each said busy and then idle, and on a
  // busy computer the restart's step or its tidying can come after the sync has ended -- a second idle that is not
  // one in the middle of the sync.  An idle between the sync's first and last busy is one; one after its last is due.
  const sigs = dev.calls.slice(resumedAt).filter(c => c.method === 'busy' || c.method === 'idle')
    .map(c => ({m: c.method, sync: c.method === 'busy' && /"what":"sync"/.test(c.args),
                line: c.method === 'busy' ? (/"line":"([^"]*)"/.exec(c.args) || [])[1] : ''}));
  const signals = sigs.map(x => x.m);
  const shown = sigs.map(x => x.m + (x.line ? ' ' + x.line : '') + (x.m === 'busy' && !x.sync ? ' [not the sync]' : ''))
    .join(' | ');
  console.log('signals after the restart: ' + shown);
  const firstSync = sigs.findIndex(x => x.sync), lastSync = sigs.map(x => x.sync).lastIndexOf(true);
  const between = sigs.filter((x, i) => x.m === 'idle' && i > firstSync && i < lastSync).length;
  check(firstSync >= 0 && between === 0 && sigs.slice(lastSync + 1).some(x => x.m === 'idle') && signals.at(-1) === 'idle',
        'The page told the shell idle once the sync was over, never between its pull and its send: ' + between +
        ' idle in the middle, ' + signals.length + ' signals' + (between ? ': ' + shown : ''));
  // a0.7.5 (P1): /__work itself, every answer, through the paced sync, the kill and the rest of it
  await new Promise(r => setTimeout(r, 3000));
  const d = analyse(await recD.stop()), pc2 = analyse(await recP.stop());
  recD = recP = null;
  console.log(said('device', d));
  console.log(said('computer', pc2));
  check(d.idleAfter.length === 1 && !d.endBusy, 'The device\'s /__work went idle once, at the end: ' + d.idleAfter.length);
  check(pc2.idleAfter.length === 1 && !pc2.endBusy,
        'The computer\'s went idle once, at the end: ' + pc2.idleAfter.length);
  check(d.ids.length === 1 && JSON.stringify(pc2.ids) === JSON.stringify(d.ids),
        'One record, one id, on both sides, through the kill: ' + JSON.stringify(d.ids) + ' ' + JSON.stringify(pc2.ids));
  check(signals.length > 0 && /received · \d+ sent/.test(await summary.innerText()), 'The completion line names both directions');
  await ctx.close();
} finally {
  for (const r of [recD, recP]) if (r) await r.stop().catch(() => {});
  await dev.close();
  console.log('app_sync_progress: ' + tally.passed + ' passed, ' + tally.failed + ' failed');
}
