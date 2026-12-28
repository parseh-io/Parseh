// SPDX-License-Identifier: GPL-3.0-or-later
/* A DOWNLOAD STARTED FROM A PAGE OUTLIVES IT, STOPS, AND STARTS AGAIN FROM WHAT ARRIVED (a0.8.3 items 6 and 7).

   Two REAL installs (tests/lib/applaunch.mjs): a DEVICE in the app mode, its pages at a phone's width, and a COMPUTER
   beside it over TLS.  The computer's practice pack of Italian-English is tests/words_fixture.py's with 12 MB of
   random bytes beside it, served a chunk at a time on a slow line (tests/app_device.py, <partner>/blob-delay): a
   stand-in for a computer on the same Wi-Fi, never the internet.

   7    "Get it from <computer>", another page at once, a sync there ("Sync now" on Settings -> Your computers, as the
        app syncs when a page is left), back: the fetch went on without the page and finished -- the sync no longer
        sweeps the part being written (the owner's failures) nor the part of a fetch that stopped (his "it started
        from zero");
   6    the piece every download has (lib/tasklist.js): its bar with done / total and sizes; **Stop** mid-way keeps
        what arrived (the part, on disk); **Start again** goes on from there (the part never shrinks); the Working…
        indicator draws the same bar;
   7    a fetch cut by the app stopped (the server killed, as Android kills it): at the next start it goes on by
        itself from what arrived, and finishes.
   Read at a phone's width in the app mode; screenshots to TMPDIR's a083-shots/C/.

     deno run --allow-all tests/app_downloads.mjs */
import { startDevice } from './lib/applaunch.mjs';
import { assert, until, sleep, done } from './lib/check.mjs';

async function py(args) {
  const out = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
  return JSON.parse(new TextDecoder().decode(out.stdout).trim().split('\n').pop());
}
const SHOTS = (Deno.env.get('TMPDIR') || Deno.env.get('HOME') + '/.cache/parseh-tests-tmp') + '/a083-shots/C';
await Deno.mkdir(SHOTS, {recursive: true});

// the ARASAAC hosts stood in for on the device (tests/app_device.py): 60 pictograms, a tenth of a second each
const dev = await startDevice({tree: 'empty', partner: true, form: 'phone', keep: !!Deno.env.get('KEEP_RUN'),
                               env: {TEST_ARASAAC_FAKE: '60,0.1'}});
const PT = dev.run + '/partner', DT = dev.tree;
const PARTS = DT + '/config/sync/packs';
function partSize() {
  try {
    for (const e of Deno.readDirSync(PARTS)) if (e.name.endsWith('.part')) return Deno.statSync(PARTS + '/' + e.name).size;
  } catch (_) { /* not yet */ }
  return 0;
}
const slow = s => Deno.writeTextFile(PT + '/blob-delay', String(s));
try {
  const made = await py(['tests/app_device.py', 'words-pack-padded', PT + '/corpus/it-en.words.db', '0', '12']);
  assert(made.size > 12e6, 'the computer\'s pack: ' + made.size + ' bytes');
  assert((await dev.pair()).body.ok, 'paired the device with the computer');
  const PC = (await dev.partnerPost('/settings/api/devices/state')).body.this.name;
  const page = dev.page || await dev.newPage('phone');
  dev.page = page;
  async function syncFromPage() {
    // "Sync now" on Settings -> Your computers, the page the person went to
    const before = Date.now() / 1000;
    await dev.open('/m/settings/devices/');
    const b = page.locator('[data-sync]').first();
    await b.waitFor({timeout: 20000});
    await b.click();
    await until(async () => {
      const st = (await dev.devicePost('/settings/api/devices/overview')).body.status;
      const ps = Object.values((st && st.partners) || {});
      return ps.length && ps.every(p => p.state !== 'running' && (p.last_ok || 0) >= before);
    }, 'the sync to its end', {ms: 120000});
  }
  await syncFromPage();
  await slow(0.5);                                   // 13 chunks of 1 MB, half a second each: about 7 s

  /* ---------------- 7: leave the page while it fetches ---------------- */
  console.log('7 the fetch goes on without its page');
  await dev.open('/words/it-en/');
  const get = page.locator('[data-wd-get]');
  await get.waitFor();
  assert((await get.textContent()).includes('Get it from ' + PC), 'offered: ' + await get.textContent());
  const offeredMB = (/· (\d+) MB/.exec(await get.textContent()) || [])[1];
  await get.click();
  await until(async () => partSize() > 0, 'the first bytes', {ms: 20000});
  const row = page.locator('[data-wd-get-task] [data-task]');
  await row.waitFor({timeout: 10000});
  await until(async () => await page.locator('[data-wd-get-task] progress.ptask-bar').count() === 1, 'its bar', {ms: 10000});
  const said = await page.locator('[data-wd-get-task] .ptask-say').textContent();
  assert(/of 1\d MB/.test(said), 'the piece says how far, in sizes: ' + said);
  // one size for one pack (a0.8.3 phase 2, review-settings 14): the piece and the button it came from say the same
  assert(said.includes('of ' + offeredMB + ' MB'), 'the piece\'s size is the button\'s (' + offeredMB + ' MB): ' + said);
  // a finger's target in the app (review-settings 16)
  const tall = await page.locator('[data-wd-get-task] [data-task-do="stop"]').evaluate(b => b.getBoundingClientRect().height);
  assert(tall >= 44, 'Stop is 44 px tall at least: ' + tall);
  assert(await page.locator('[data-wd-get-task] [data-task-do="stop"]').textContent() === 'Stop', 'and offers Stop');
  // the box is asked again every two seconds while it runs: Stop stays the same element, and keeps the focus
  // (a0.8.3 phase 3: drawn anew each time, a press across a drawing was lost)
  await slow(2);                                     // the rest at two seconds a chunk while this looks
  await page.locator('[data-wd-get-task] [data-task-do="stop"]').evaluate(b => { b.__same = 1; b.focus(); });
  const sayThen = await page.locator('[data-wd-get-task] .ptask-say').textContent();
  await page.waitForTimeout(4500);   // the box is asked again every 2 s: two askings, and half a second over
  const same = await page.locator('[data-wd-get-task] [data-task-do="stop"]').evaluate(b => [b.__same === 1, document.activeElement === b]);
  const sayNow = await page.locator('[data-wd-get-task] .ptask-say').textContent();
  assert(same[0] && same[1] && sayNow !== sayThen, 'two askings later Stop is the same button, still focused, and the words moved on: ' +
    JSON.stringify([same, sayThen, sayNow]));
  await slow(0.5);
  await page.screenshot({path: SHOTS + '/7-fetching-phone.png'});
  // the Working… indicator draws the same bar (lib/activity.js, unit "bytes")
  const act = await (await fetch(dev.base + '/__activity', {headers: {Cookie: 'parseh_app_key=' + dev.key}})).json();
  const mine = (act.running || []).find(e => /practice pack/.test(e.label));
  assert(mine && mine.unit === 'bytes' && mine.total > 12e6, 'the Working… indicator has it with its bytes: ' + JSON.stringify(mine));
  const atLeave = partSize();
  await syncFromPage();                             // away from the page, and a sync while it fetches
  assert(partSize() >= atLeave || partSize() === 0, 'the sync left the part being written (' + partSize() + ' ≥ ' + atLeave + ')');
  await dev.open('/words/it-en/');
  await page.waitForSelector('[data-pack-state="current"]', {timeout: 90000});
  assert(true, 'back on the page: the pack came, though its page was left and a sync ran in the middle');
  assert(partSize() === 0, 'no part left behind');

  /* ---------------- 6: Stop mid-way, Start again from what arrived ---------------- */
  console.log('6 Stop, then Start again');
  // the pack deleted here (its own button), so it is offered again
  const del = await dev.devicePost('/words/api/pack-delete', {code: 'it', gloss: 'en'});
  assert(del.status === 200, 'the pack deleted: ' + JSON.stringify(del.body));
  await dev.open('/words/it-en/');
  await page.locator('[data-wd-get]').click();
  await until(async () => partSize() > 3e6, 'three MB arrived', {ms: 30000});
  await page.locator('[data-wd-get-task] [data-task-do="stop"]').click();
  await until(async () => (await page.locator('[data-wd-get-task] [data-task]').getAttribute('data-task-state')) === 'stopped', 'stopped', {ms: 15000});
  const kept = partSize();
  const sayStopped = await page.locator('[data-wd-get-task] .ptask-say').textContent();
  assert(kept > 3e6 && /^Stopped: [\d.]+ MB of 1\d MB arrived and are kept/.test(sayStopped), 'Stop kept what arrived (' + kept + ' bytes): ' + sayStopped);
  assert(await page.locator('[data-wd-get-task] [data-task-do="go-on"]').textContent() === 'Start again', 'and offers Start again');
  // review-settings 14, 16, 11: one way in (no "Get it from …" beside its Start again), its buttons a finger's size,
  // its heading the thing's name
  await until(async () => !(await page.locator('[data-wd-get]').first().isVisible().catch(() => false)), 'no "Get it from" beside the stopped fetch', {ms: 10000});
  const hs = await page.locator('[data-wd-get-task] [data-task-do]').evaluateAll(l => l.map(b => b.getBoundingClientRect().height));
  assert(hs.length === 2 && hs.every(h => h >= 44), 'Start again and Close are 44 px tall at least: ' + hs.join(', '));
  assert(await page.locator('[data-wd-get-task] [data-task-do="cancel"]').textContent() === 'Close', 'its other button is Close, not Cancel');
  assert(/^The practice pack from /.test(await page.locator('[data-wd-get-task] .ptask-name').textContent()), 'the heading names it, without "Getting"');
  await page.screenshot({path: SHOTS + '/6-stopped-phone.png'});
  await sleep(1500);   // a thing that must NOT happen: 1.5 s, three chunks' time at 0.5 s a chunk, and not a byte more
  assert(partSize() === kept, 'nothing more arrives once stopped');
  await syncFromPage();                              // a sync while it is stopped: the part stays (the owner's "from zero")
  assert(partSize() === kept, 'a sync left the stopped part: ' + partSize());
  await dev.open('/words/it-en/');
  await page.locator('[data-wd-get-task] [data-task-do="go-on"]').click();
  let least = Infinity;
  await until(async () => { const s = partSize(); if (s) least = Math.min(least, s); return s > kept + 1e6; }, 'more after Start again', {ms: 30000});
  assert(least >= kept, 'Start again went on from what arrived (never under ' + kept + ': ' + least + ')');

  /* ---------------- 7: the app stopped in the middle ---------------- */
  console.log('7 a fetch cut by the app stopped goes on by itself');
  const before = partSize();
  let low = Infinity, watching = true;
  (async () => { while (watching) { const s = partSize(); if (s) low = Math.min(low, s); await sleep(50); } })();
  await dev.killBySystem();
  // the Done pill (review-settings 17): watched from here on, as a person would see it when the pack comes
  let doneSaid = null, watchingDone = true;
  (async () => {
    while (watchingDone) {
      const d = await page.evaluate(() => {
        const e = document.querySelector('#parseh-activity .pa-say');
        return e && /^Done/.test(e.textContent) && e.getBoundingClientRect().width > 2 ? {t: e.textContent, cut: e.scrollHeight > e.clientHeight + 1} : null;
      }).catch(() => null);
      if (d && !doneSaid) doneSaid = d;
      await sleep(150);
    }
  })();
  await until(async () => partSize() > before + 1e6 || partSize() === 0, 'the fetch going on after the start', {ms: 60000});
  watching = false;
  assert(low >= before, 'after the start it went on from the part (never under ' + before + ': ' + low + ')');
  await dev.open('/words/it-en/');
  await page.waitForSelector('[data-pack-state="current"]', {timeout: 90000}).catch(async e => {
    await page.screenshot({path: SHOTS + '/7-after-kill-FAILED.png'});
    console.log((await page.locator('body').innerText()).slice(0, 1500));
    throw e;
  });
  assert(await page.$('[data-pack-state="current"]'), 'after the kill, it went on by itself from ' + before + ' bytes and the pack came');
  try { await until(async () => doneSaid, 'the Done pill', {ms: 8000}); }
  catch (_) { /* a timeout is an answer here: doneSaid stays null, and the check below is red with it */ }
  watchingDone = false;
  assert(doneSaid && /^Done: the practice pack from /.test(doneSaid.t) && !doneSaid.cut,
        'the Done pill names the pack, whole, and not "Done: Getting…": ' + JSON.stringify(doneSaid));
  await page.setViewportSize({width: 1280, height: 800});
  await page.screenshot({path: SHOTS + '/7-done-wide.png'});
  await page.setViewportSize({width: 390, height: 844});

  /* ---------------- 6: ARASAAC on the device: the piece, Stop, Start again ---------------- */
  console.log('6 ARASAAC in the app: bar, Stop, Start again');
  await dev.open('/m/settings/reading/');
  // one wording for one button (review-settings 18): Reading help says "Get the pictures for Words · …", as Words does
  const wordsOnly = page.locator('[data-arasaac] [data-get-words]');
  if (await wordsOnly.count()) assert(/^Get the pictures for Words · \d+ (KB|MB)…$/.test((await wordsOnly.textContent()).trim()),
                                     'the pictures for Words, worded as on the Words page: ' + await wordsOnly.textContent());
  const small = page.locator('[data-arasaac] [data-get-arasaac]').first();
  await small.waitFor({timeout: 20000});
  await small.click();
  await page.locator('button', {hasText: /^Get ·/}).last().click();
  // the piece every download has, in the pictograms' own card where Get was tapped (review-settings 15)
  const piece = '[data-arasaac] [data-ar-task]';
  const ar = page.locator(piece + ' [data-task]');
  await until(async () => /\d+ of 60$/.test(await page.locator(piece + ' .ptask-say').textContent()) &&
    (await ar.getAttribute('data-task-state')) === 'running', 'the pictures counted', {ms: 30000});
  assert(await page.locator(piece + ' progress.ptask-bar').count() === 1, 'the pictograms have a bar on the device, in their card: ' +
    await page.locator(piece + ' .ptask-say').textContent());
  await until(async () => (await page.locator('[data-arasaac] [data-get-arasaac]').count()) === 0, 'no Get while it fetches', {ms: 10000});
  assert(true, 'while it fetches, the card has no Get beside its bar');
  const arStop = await page.locator(piece + ' [data-task-do="stop"]').evaluate(b => {
    const c = getComputedStyle(b); return {h: b.getBoundingClientRect().height, min: c.minHeight, d: c.display, box: c.boxSizing}; });
  assert(arStop.h >= 44, 'its Stop is 44 px tall: ' + JSON.stringify(arStop));
  await page.screenshot({path: SHOTS + '/6-arasaac-fetching-phone.png'});
  const pill = await (await fetch(dev.base + '/__activity', {headers: {Cookie: 'parseh_app_key=' + dev.key}})).json();
  const arAct = (pill.running || []).find(e => /ARASAAC/.test(e.label));
  assert(arAct && arAct.unit === 'items' && arAct.total === 60, 'and in the Working… indicator, counted: ' + JSON.stringify(arAct));
  await page.locator(piece + ' [data-task-do="stop"]').click();
  await until(async () => (await ar.getAttribute('data-task-state')) === 'stopped', 'the pictograms stopped', {ms: 20000});
  const arSaid = await page.locator(piece + ' .ptask-say').textContent();
  const arHere = /^Stopped: (\d+) of 60 are here and are kept$/.exec(arSaid);
  assert(arHere && +arHere[1] > 0 && +arHere[1] < 60, 'Stop kept what arrived: ' + arSaid);
  assert(await page.locator(piece + ' .ptask-name').textContent() === 'The ARASAAC pictograms', 'stopped, its heading no longer says "Getting"');
  await page.screenshot({path: SHOTS + '/6-arasaac-stopped-phone.png'});
  await page.locator(piece + ' [data-task-do="go-on"]').click();
  // (the card is drawn anew when the fetch goes live again, its piece empty until its first answer: the server says
  // when it is over)
  await until(async () => (await dev.devicePost('/settings/api/arasaac/state', {})).body.arasaac.state === 'installed', 'the pictograms finished', {ms: 60000});
  const st = (await dev.devicePost('/settings/api/arasaac/state', {})).body.arasaac;
  assert(st.state === 'installed' && st.pictograms === 60, 'Start again finished them: ' + st.state + ', ' + st.pictograms);
} finally {
  await Deno.remove(PT + '/blob-delay').catch(() => {});
  await dev.close();
}
done();
