// SPDX-License-Identifier: GPL-3.0-or-later
/* EVERY DOOR ANSWERS AT LAUNCH (a0.8.0 U5, the owner: "at launch I could not even open the books door, everything was
   unresponsive"; the numbers in TODOs/a080-evaluation/app-launch.md, the design in docs/app.md "The launch").  Run
   alone: it times a tap.

     deno run --allow-all tests/app_doors.mjs        (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)

   The device (tests/lib/applaunch.mjs: the app mode, a device's limits, a phone upright) with a shelf the size of the
   owner's (tests/app_device.py owner-shelf, without the narration's bytes: 6 books, 27 videos, 172 documents, 3 decks
   of 3440 exercises).

     U  a launch as it was used: each door opened once (what the pages knew is kept)
     H  the next launch with the studio's start-up HELD (tests/app_device.py, <tree>/hold-studio) -- with the studio's
        load, the launch's heaviest work on a slow device, which the decks door waited for, and then for every
        exercise read twice:
        a tap on the books, the videos and the decks door each shows its list within BOUND_MS of the tap; the decks
        are the last launch's, faded and inert (data-last-known), still read in light, dark and sepia (U4's
        contrast rule, tests/lib/faded_contrast.mjs), and the studio is still held when they show
     R  the studio let go: the decks page draws this launch's cards in the same place, live again

   The bound is generous (a door answers in a fifth of a second here) and far below the hold (two minutes). */
import { startDevice } from './lib/applaunch.mjs';
import { fadedContrast } from './lib/faded_contrast.mjs';

const BOUND_MS = 5000;
const tally = {passed: 0, failed: 0};
function check(words, ok, detail = '') {
  if (ok) tally.passed++; else tally.failed++;
  console.log((ok ? '  ok   ' : '  FAIL ') + words + (!ok && detail ? ' -- ' + String(detail).slice(0, 500) : ''));
  return !!ok;
}
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
async function py(args) {
  const out = await new Deno.Command(PY, {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
  return new TextDecoder().decode(out.stdout).trim();
}
async function exists(p) { try { await Deno.stat(p); return true; } catch (_) { return false; } }
const text = () => (document.body ? document.body.innerText : '');
const DOORS = [
  {name: 'the books door', door: '/books/', page: '/m/books/', shown: () => /\(owner 0\)/.test(document.body ? document.body.innerText : '')},
  {name: 'the videos door', door: '/youtube/', page: '/m/videos/', shown: () => /Channel 0|Owner video/.test(document.body ? document.body.innerText : '')},
  {name: 'the decks door', door: '/exercises/', page: '/exercises/', shown: () => /Owner deck 0/.test(document.body ? document.body.innerText : '')},
];

const dev = await startDevice({tree: 'seeded', partner: false});
const HOLD = dev.tree + '/hold-studio';
let ctx = null;
try {
  await py(['tests/app_device.py', 'owner-shelf', dev.tree, '0']);
  // U: the launch before, each door opened once
  await dev.server.stop();
  await dev.server.start();
  ctx = await dev.newContext('phone');
  for (const D of DOORS) {
    const p = await ctx.newPage();
    await p.goto(dev.base + D.page, {timeout: 120000});
    await p.waitForFunction(D.shown, null, {timeout: 120000, polling: 100});
    if (D.door === '/exercises/')       // the decks list answered (and kept): the cards are this launch's
      await p.waitForFunction(() => !document.querySelector('#deck-cards[data-last-known]') &&
                              document.querySelectorAll('#deck-cards > *').length >= 3, null, {timeout: 120000});
    await p.close();
  }
  await ctx.close();
  ctx = null;

  // H: the next launch, the studio's start-up held
  await Deno.writeTextFile(HOLD, 'held');
  await dev.server.stop();
  await dev.server.start();
  ctx = await dev.newContext('phone');
  const decks = {};
  for (const D of DOORS) {
    const page = await ctx.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(String(e.message || e)));
    await page.goto(dev.base + '/', {waitUntil: 'domcontentloaded', timeout: 60000});
    const door = page.locator('a.m-door[href="' + D.door + '"]').first();
    await door.waitFor({timeout: 60000});
    const tapped = Date.now();
    await door.click({noWaitAfter: true});
    const shown = await page.waitForFunction(D.shown, null, {timeout: BOUND_MS, polling: 50}).then(() => Date.now() - tapped, () => null);
    check(D.name + ' tapped while the studio starts: its list within ' + BOUND_MS + ' ms of the tap', shown !== null,
          'not in ' + BOUND_MS + ' ms; the page says: ' + (await page.evaluate(text).catch(() => '')).replace(/\s+/g, ' ').slice(0, 200) +
          (errors.length ? '; its errors: ' + errors.join(' | ') : ''));
    if (shown !== null) console.log('       (' + shown + ' ms)');
    if (D.door === '/exercises/') {
      decks.page = page;
      const marks = await page.evaluate(() => { const c = document.getElementById('deck-cards');
        return c ? {lastKnown: c.hasAttribute('data-last-known'), inert: c.inert, n: c.children.length} : null; });
      check('the decks drawn are the last launch\'s: faded and inert until this launch\'s answer',
            marks && marks.lastKnown && marks.inert && marks.n >= 3, JSON.stringify(marks));
      check('and the studio\'s start-up was still held when they showed', await exists(HOLD));
      // the faded cards still READ (U4's rule, tests/lib/faded_contrast.mjs): every text run 4.5 : 1 where it is the ink
      for (const theme of ['light', 'dark', 'sepia']) {
        const low = await page.evaluate(fadedContrast, theme);
        check(`the faded decks read in ${theme} (${low.n} runs, lowest ${low.min} : 1)`,
              low.n > 0 && !low.bad.length, JSON.stringify(low.bad.slice(0, 4)));
      }
    } else await page.close();
  }

  // R: the studio let go -- this launch's cards in the same place
  await Deno.remove(HOLD).catch(() => {});
  if (decks.page) {
    const live = await decks.page.waitForFunction(() => { const c = document.getElementById('deck-cards');
      return c && !c.hasAttribute('data-last-known') && !c.inert && c.children.length >= 3 &&
             /Owner deck 0/.test(c.innerText); }, null, {timeout: 120000, polling: 100}).then(() => true, () => false);
    check('the studio loaded: the decks page draws this launch\'s cards in their place, live again', live);
  }
} catch (e) {
  tally.failed++;
  console.log('  FAIL the suite stopped: ' + (e.stack || e));
} finally {
  await Deno.remove(HOLD).catch(() => {});
  if (ctx) await ctx.close().catch(() => {});
  await dev.close();
}
console.log('app_doors: ' + tally.passed + ' passed, ' + tally.failed + ' failed');
Deno.exit(tally.failed ? 1 : 0);
