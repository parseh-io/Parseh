// SPDX-License-Identifier: GPL-3.0-or-later
/* HOW THE LAST SYNC ENDED, ON THE ROW (a0.8.3; lib/devicespage.py ended(), lib/appsettings.js "Your computers",
   lib/syncexchange.py _ended).  Three real installs: a device (app mode, tests/lib/applaunch.mjs) and its computer A,
   and a second computer B paired with A.  Driven in Chromium, the rows read from the pages after each sync:

   (a) on A's Settings -> Devices, B's row after a good sync: "synced today hh:mm · all received";
   (b) B stopped (SIGSTOP: an unreachable computer answers nothing), "Sync now" pressed on A's page: the row says
       "the last sync failed today hh:mm: <why> · the one before succeeded today hh:mm";
   (c) B back (SIGCONT), "Sync now" again: "synced … · all received", and no word of the old failure;
   (d) the device's own "Your computers" card: A stopped, Sync now -> "the last sync failed …", A back, Sync now ->
       "synced just now", the failure gone; and A's row of the device (a partner that only calls) says it synced.
   (e) a0.8.3 phase 2 (TODOs/phase2/review-settings.md 20-26, 10, 21, 34): the reason of a failure said once, in words
       that agree with what happened, never the list of addresses under the row; the first sync's offer gone once
       a sync went through; one word for unpairing (Remove…) on both sides; one style of time on a row and no
       "holds 0 of 0"; the page's links in its accent; the copy's button inside its card at 390; on the device no
       "not tried yet" beside "synced", unticked rounds in the dark palette's colours, and the bar's title on two
       panes.

   Run: CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/devices_sync_outcome.mjs
   SHOTS=<dir> keeps a screenshot of each row's state. */
import { chromium } from 'npm:playwright-core@1.52.0';
import { startDevice, freePort, PY, ROOT } from './lib/applaunch.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
const td = new TextDecoder();
const SHOTS = Deno.env.get('SHOTS') || '';
let passed = 0;
const failed = [];
const check = (v, m) => { if (v) { passed++; console.log('  ok', m); } else { failed.push(m); console.log('  FAIL', m); } };
async function post(port, route, body = {}) {
  const out = await new Deno.Command(PY, {args: ['tests/app_device.py', 'post', 'https', String(port), route,
    JSON.stringify(body)], cwd: ROOT, stdout: 'piped', stderr: 'piped'}).output();
  return JSON.parse(td.decode(out.stdout).trim());
}
async function until(fn, what, seconds = 120) {
  for (const t = Date.now(); Date.now() - t < seconds * 1000;) {
    const v = await fn().catch(() => null);
    if (v) return v;
    await sleep(500);
  }
  throw Error('timed out: ' + what);
}
const norm = s => String(s || '').replace(/\s+/g, ' ').trim();
// the reason of a failure said once: one "failed", one of each of its phrases, no "Unreachable:" dump under it
const once = t => (t.match(/the last sync failed/g) || []).length === 1 && (t.match(/did not answer within/g) || []).length <= 1 &&
                  (t.match(/could not be reached/g) || []).length <= 1 && !/Unreachable/.test(t);

const dev = await startDevice({tree: 'empty', partner: true, form: 'phone'});
let B, browser;
try {
  // B: a second computer, as the device's partner is one (tests/app_device.py partner)
  const bPort = freePort(), bTree = dev.run + '/computer-b';
  const env = {...Deno.env.toObject(), APPDEV_PARENT: String(Deno.pid)};
  for (const k of Object.keys(env)) if (/^(PARSEH_APP|APPDEV_LIMITS)/.test(k)) delete env[k];
  const log = await Deno.open(dev.run + '/computer-b.log', {write: true, create: true});
  B = new Deno.Command(PY, {args: ['tests/app_device.py', 'partner', bTree, String(bPort)], cwd: ROOT, env,
                            stdout: log.writable ? 'piped' : 'null', stderr: 'piped'}).spawn();
  B.stdout.pipeTo(log.writable);
  B.stderr.pipeTo((await Deno.open(dev.run + '/computer-b.err', {write: true, create: true})).writable);
  await until(async () => (await post(bPort, '/settings/api/devices/state')).status === 200, 'B starts', 90);

  // the device paired with A, its first sync over
  const pd = await dev.pair();
  check(pd.status === 200, 'the device paired with A');
  const aId = (await dev.devicePost('/settings/api/devices/state')).body.partners[0].id;
  await until(async () => {
    const s = (await dev.devicePost('/settings/api/devices/overview')).body;
    const st = ((s.status || {}).partners || {})[aId] || {};
    return st.last_ok && st.state !== 'running';
  }, "the device's first sync ends");

  // B paired with A
  const offer = (await post(dev.partnerPort, '/settings/api/devices/pair-start')).body;
  const pb = await post(bPort, '/settings/api/devices/pair-enter',
    {code: offer.said, address: `127.0.0.1:${dev.partnerPort}`, fingerprint: offer.fingerprint});
  check(pb.status === 200, 'B paired with A: ' + JSON.stringify(pb.body).slice(0, 120));
  // B as A lists it: the partner that is a computer (the other is the device, which only calls)
  const bId = (await post(dev.partnerPort, '/settings/api/devices/state')).body.partners
    .find(p => !(p.device || {}).calls_only).id;

  // A's own Settings -> Devices, in Chromium
  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
  const ctx = await browser.newContext({ignoreHTTPSErrors: true, viewport: {width: 1100, height: 900}});
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  const aBase = `https://127.0.0.1:${dev.partnerPort}`;
  const rowB = () => page.locator(`[data-partner="${bId}"]`);
  async function readRow(re, what) {
    return await until(async () => {
      await page.goto(aBase + '/settings/devices/');
      await page.waitForSelector('main[data-loaded]', {timeout: 20000});
      const t = norm(await rowB().textContent());
      return !/syncing now/.test(t) && re.test(t) ? t : null;
    }, what);
  }
  async function syncNow() {
    await page.goto(aBase + '/settings/devices/');
    await page.waitForSelector('main[data-loaded]', {timeout: 20000});
    await page.click(`[data-sync="${bId}"]`);
    await sleep(2000);
  }
  async function shot(name, loc) {
    if (!SHOTS) return;
    await Deno.mkdir(SHOTS, {recursive: true});
    await loc.screenshot({path: `${SHOTS}/${name}.png`}).catch(() => {});
  }
  const HM = '(today|yesterday) \\d\\d:\\d\\d';

  // (a) a good sync
  await syncNow();
  let t = await readRow(new RegExp('synced ' + HM), 'the row says it synced');
  console.log('  row:', t);
  check(new RegExp('synced ' + HM + ' · all received').test(t), '(a) a good sync: "synced today hh:mm · all received"');
  check(await page.locator('[data-first]').isHidden(), '(e) synced with a partner: no "holds nothing yet, its first sync…" offer');
  check(norm(await rowB().locator('[data-remove]').textContent()) === 'Remove…', '(e) Remove… (it asks first)');
  // the link to Network in "Pair a computer or a device" is the page's accent, not the browser's blue
  const blue = await page.evaluate(() => [...document.querySelectorAll('main a[href="/settings/network/"]')]
    .filter(a => a.offsetParent).map(a => getComputedStyle(a).color));
  check(blue.length && blue.every(c => c !== 'rgb(0, 0, 238)'), '(e) the Network link in the accent: ' + blue.join(' '));
  // at 390 the copy's button stays inside its section
  await page.setViewportSize({width: 390, height: 844});
  const over = await page.evaluate(() => {
    const b = document.querySelector('[data-new-identity]'), r = b.getBoundingClientRect();
    return {right: r.right, w: document.documentElement.clientWidth, sw: document.documentElement.scrollWidth};
  });
  check(over.right <= over.w + 0.5 && over.sw <= over.w, '(e) at 390 the button "This is a copy…" stays on the screen: ' + JSON.stringify(over));
  await page.setViewportSize({width: 1100, height: 900});
  check(!/sync failed|error/.test(t), '(a) and no failure');
  await shot('a-good', rowB());

  // (b) B stopped: the sync fails
  Deno.kill(B.pid, 'SIGSTOP');
  await syncNow();
  t = await readRow(/the last sync failed/, 'the row says the sync failed');
  console.log('  row:', t);
  check(new RegExp('the last sync failed ' + HM + ': .+ · the one before succeeded ' + HM).test(t),
        '(b) a failed sync: "the last sync failed today hh:mm: <why> · the one before succeeded today hh:mm"');
  check(/failed [^·]*: [^(·]+ · the one before/.test(t) && !/Unreachable:/.test(t), '(b) the why in plain words, without the list of addresses');
  // (e) the row as a person reads it, the meter under it included: no address, the reason once
  check(!/Connection refused|127\.0\.0\.1:|no answer;/.test(t), '(e) no list of addresses under the row: ' + t.slice(0, 160));
  check(once(t), '(e) the reason said once');
  // what it says agrees with what happened: silent everywhere, refused everywhere, or one silent and the others refusing
  check(/(did not answer within \d+ s( ·|$)|none of its addresses answered|did not answer within \d+ s, and its other addresses refused)/.test(t),
        '(e) the reason agrees with the addresses (never "did not answer within 30 s" over "Connection refused")');
  check(!/last error/.test(t), '(b) no "last error:" left');
  await shot('b-failed', rowB());

  // (c) B back: the next good sync clears it
  Deno.kill(B.pid, 'SIGCONT');
  await syncNow();
  t = await readRow(new RegExp('synced ' + HM), 'the row says it synced again');
  console.log('  row:', t);
  check(new RegExp('synced ' + HM + ' · all received').test(t), '(c) a good sync after a failed one: "synced … · all received"');
  check(!/sync failed|error|Unreachable/.test(t), '(c) the old failure is gone from the row');
  await shot('c-good-again', rowB());

  // (d) the device's side: its card of A
  const card = () => dev.page.locator(`[data-partner="${aId}"]`);
  async function deviceCard(re, what) {
    return await until(async () => {
      await dev.open('/m/settings/devices/');
      await card().waitFor({timeout: 20000});
      const t = norm(await card().textContent());
      return !/syncing now/.test(t) && re.test(t) ? t : null;
    }, what);
  }
  async function deviceSync() {
    await dev.open('/m/settings/devices/');
    await card().locator('[data-sync]').click();
    await sleep(2000);
  }
  dev.partnerAway();
  await deviceSync();
  t = await deviceCard(/the last sync failed/, "the device's card says the sync failed");
  console.log('  card:', t);
  check(/the last sync failed (just now|\d+ min ago): .+ · the one before succeeded/.test(t),
        "(d) the device's card: the last sync failed …: <why> · the one before succeeded …");
  check(!/Connection refused|127\.0\.0\.1:|Unreachable:/.test(t), "(e) the device's card: no list of addresses, no \"Unreachable:\"");
  check(once(t), "(e) the device's card: the reason said once");
  check(norm(await card().locator('[data-forget]').textContent()) === 'Remove…', "(e) the device's card says Remove…, as the computer");
  await shot('d-device-failed', card());
  dev.partnerBack();
  await deviceSync();
  t = await deviceCard(/synced (just now|\d+ min ago)/, "the device's card says it synced");
  console.log('  card:', t);
  check(!/sync failed|Unreachable/.test(t), "(d) the device's card after a good sync: no failure left");
  check(!/not tried yet/.test(t), "(e) the device's card after a sync: never \"not tried yet\" beside \"synced\"");
  // the first drawing (the last launch's, faded) says nothing of whether the computer answers
  await dev.page.reload({waitUntil: 'domcontentloaded'});
  const first = norm(await card().textContent({timeout: 20000}).catch(() => ''));
  check(!/not tried yet/.test(first), "(e) the first drawing of the card: no \"not tried yet\": " + first.slice(0, 120));
  // the dark palette: an unticked round of Background sync is drawn dark, as the ticked one is
  await dev.page.evaluate(() => window.Parseh && Parseh.theme && Parseh.theme.set('dark'));
  await dev.page.waitForSelector('input[name=as-bg]');
  const scheme = await dev.page.evaluate(() => [...document.querySelectorAll('input[name=as-bg]')]
    .filter(i => !i.checked).map(i => getComputedStyle(i).colorScheme));
  check(scheme.length && scheme.every(c => /dark/.test(c)), '(e) dark: the unticked rounds follow the palette: ' + scheme.join(' '));
  await dev.page.evaluate(() => window.Parseh && Parseh.theme && Parseh.theme.set('auto'));
  // a tablet sideways (two panes): the bar says where this is
  await dev.turn('tablet-sideways');
  await sleep(800);
  const barTitle = await dev.page.evaluate(() => {
    const t = document.querySelector('.dk-bar-title'), b = t && t.closest('.dk-bar-quiet');
    return t && !b && t.getBoundingClientRect().width > 0 ? t.textContent.trim() : '';
  });
  check(barTitle === 'Settings', '(e) tablet sideways: the bar\'s title is drawn ("' + barTitle + '")');
  await dev.turn('phone');
  await shot('d-device-good', card());
  // A's row of the device (a partner that only calls)
  await page.goto(aBase + '/settings/devices/');
  await page.waitForSelector('main[data-loaded]', {timeout: 20000});
  t = norm(await page.locator('li[data-kind="device"]').first().textContent());
  console.log('  row:', t);
  check(new RegExp('synced ' + HM).test(t) && !/sync failed|error/.test(t), "(d) A's row of the device says it synced, no failure");
  check(new RegExp('it called ' + HM).test(t) && !/\d{4}, \d\d:\d\d/.test(t), "(e) A's row of the device: one style of time: " + t.slice(0, 140));
  check(!/holds \d+ of \d+ ·/.test(t), "(e) A's row of the device: no bare \"holds 0 of 0 · 1 KB\"");
  await shot('d-device-row-on-A', page.locator('li[data-kind="device"]').first());
  check(errors.length === 0, 'no error in the pages: ' + errors.join(' / '));
} catch (e) {
  failed.push(String(e && e.stack || e));
  console.log('  FAIL', e);
} finally {
  if (browser) await browser.close();
  if (B) { try { Deno.kill(B.pid, 'SIGCONT'); B.kill('SIGTERM'); await B.status; } catch (_) { /* gone */ } }
  await dev.close();
}
console.log(`\n${passed} passed, ${failed.length} failed`);
Deno.exit(failed.length ? 1 : 0);
