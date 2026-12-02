// SPDX-License-Identifier: GPL-3.0-or-later
import { startDevice } from './applaunch.mjs';
const MiB = 1 << 20;
Deno.env.set('TEST_SYNC_PAUSE', '1');
const dev = await startDevice({tree: 'empty', partner: true});
// every check counted, and the count said at the end as the other suites say it (a0.7.5: it printed none); the first
// failure still ends the run, since the checks after it follow from it
const tally = {passed: 0, failed: 0};
function check(value, words) {
  if (!value) { tally.failed++; console.log('FAIL ' + words); throw Error(words); }
  tally.passed++; console.log('  ok   ' + words);
}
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
  check(requests.filter(([op,o]) => op === 'sync.unit' && o.unit === 'book:english/a-short').length === 1,
    'The completed book was requested exactly once across both processes');
  await dev.page.waitForFunction(async () => !(await (await fetch('/__work')).json()).busy);
  await dev.page.waitForFunction(() => !document.querySelector('[data-sync-progress]:not([hidden]) progress:not([hidden])'));
  const summary = dev.page.locator('[data-sync-progress]:visible').filter({hasText: /received|sent/});
  await summary.waitFor();
  console.log('hub after completion:', await summary.innerText());
  check(dev.calls.filter(c => c.method === 'idle').length > 0, 'Shell received idle');
  // The device's sync is its pull and then its send: the shell is never told idle between the two
  const signals = dev.calls.slice(resumedAt).filter(c => c.method === 'busy' || c.method === 'idle').map(c => c.method);
  check(signals.lastIndexOf('idle') === signals.length - 1 && signals.indexOf('idle') === signals.length - 1,
        'Idle came once, after the send, never between the pull and the send: ' + signals.length + ' signals');
  check(signals.length > 0 && /received · \d+ sent/.test(await summary.innerText()), 'The completion line names both directions');
  await ctx.close();
} finally {
  await dev.close();
  console.log('app_sync_progress: ' + tally.passed + ' passed, ' + tally.failed + ' failed');
}
