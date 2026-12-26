// SPDX-License-Identifier: GPL-3.0-or-later
/* READING HELP DOES NOT MOVE UNDER A FINGER (a0.8.7): "Glossing by Parseh" (lib/glossladder.js, a card of a thousand
   pixels on a phone) and the online dictionaries' switch sit at the top of Reading help and fill after requests of
   their own. The cards under them -- a language's -- are shown only once both are in place, so a card's top never moves
   once it can be seen. Driven with both answers held back (the glossing 2 s, the switch 1.5 s):

     * the computer's page (/settings/reading-help/, the computer's browser at 1280 and at 390), light and dark;
     * the app's sheet (Settings → Reading help, through tests/lib/applaunch.mjs), phone and tablet, light and dark.
   Each: the Persian card seen, its top (where a finger is) the same in every frame it was seen, the ladder filled.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/reading_help_steady.mjs */
import { chromium } from 'npm:playwright-core@1.52.0';
import { startDevice, ROOT, PY } from './lib/applaunch.mjs';
import { check, onPage, sleep, still, until, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

Deno.chdir(ROOT);
const TMPD = Deno.env.get('TMPDIR') || '/tmp';

// every frame the card can be seen (nothing hides it): its top on the page, which is where a finger finds it once the
// page is scrolled to it (the page is not scrolled here: on the screen or under it, the same number)
function watch(sel) {
  if (window.__watching) return;
  window.__watching = true;
  window.__tops = [];
  const step = () => {
    const c = document.querySelector(sel);
    if (c) {
      const r = c.getBoundingClientRect();
      const seen = c.checkVisibility({visibilityProperty: true}) && r.height > 0;
      if (seen) window.__tops.push(Math.round((r.top + scrollY) * 10) / 10);
    }
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
// THE FIXTURE: both answers held back (the glossing 2 s, the switch 1.5 s), the slow server the card must not move
// for; `let_go` holds what was asked and what was let through, which the judging waits for
async function slow(target) {
  const let_go = {asked: new Set(), through: new Set()};
  const hold = (kind, ms) => async r => { let_go.asked.add(kind); await sleep(ms); let_go.through.add(kind); return r.continue(); };
  await target.route('**/settings/api/glossing**', hold('glossing', 2000));    // the fixture's hold: the glossing answer 2 s late
  await target.route('**/dictionary/api/online?**', hold('online', 1500));     // the fixture's hold: the switch's answer 1.5 s late
  return let_go;
}
async function judge(p, tag, let_go) {
  const filled = await onPage(p, () => !!document.querySelector('[data-gloss-ladder] .gl-card, [data-gloss-ladder] .gl-none'), null,
                              `${tag}: the ladder filled`, {ms: 20000}).then(() => '', e => e.message);
  // the old 800 ms: both held answers let through and the page at rest after them -- the card seen and its place,
  // the ladder's height, standing still -- so every frame after the last answer is among those judged
  const settled = filled || await until(() => let_go.asked.size && [...let_go.asked].every(k => let_go.through.has(k)),
                                        `${tag}: every held answer the page asked let through`, {ms: 20000})
    .then(() => still(() => p.evaluate(() => { const c = document.querySelector('[data-lang-card="fa"]'), l = document.querySelector('[data-gloss-ladder]');
                                              return [c ? Math.round(c.getBoundingClientRect().top + scrollY) : null, l ? l.offsetHeight : null]; }),
                      `${tag}: the card and the ladder at rest after the answers`, {quiet: 500, ms: 15000}))
    .then(() => '', e => e.message);
  check(!filled, `${tag}: the ladder filled (its answer held back 2 s)`, filled || undefined);
  const tops = await p.evaluate(() => window.__tops);
  const lo = Math.min(...tops), hi = Math.max(...tops);
  check(tops.length > 0 && !settled, `${tag}: the Persian card seen, the page at rest after the held answers`, settled || undefined);
  check(tops.length > 0 && hi - lo <= 1, `${tag}: its top never moved once seen (${tops.length} frames, ${lo}–${hi} px)`,
        [...new Set(tops)].slice(0, 8).join(', '));
  const theme = await p.evaluate(() => document.documentElement.getAttribute('data-theme'));
  return {theme};
}

// ---- the computer's page
{
  const hub = await startServer({harness: 'tests/glossjob_harness.py', build: ['build', '{tree}'], args: ['serve', '{tree}', '{port}'],
                                 ready: '/', stdout: 'null'});
  const B = hub.base;
  const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
  try {
    for (const [w, h] of [[1280, 900], [390, 844]]) for (const t of ['light', 'dark']) {
      const tag = `computer ${w} ${t}`;
      const ctx = await br.newContext({viewport: {width: w, height: h}, colorScheme: t});
      await ctx.addInitScript(watch, '[data-lang-card="fa"]');
      const let_go = await slow(ctx);
      const p = await ctx.newPage();
      await p.goto(`${B}/settings/reading-help/`);
      // the computer's theme is the computer's preference: set as its button sets it (lib/parseh.js)
      await p.evaluate(x => { try { localStorage.setItem('parseh_theme', x); if (window.ParsehPrefs) ParsehPrefs.themeChanged(x);
        if (window.Parseh && Parseh.theme) Parseh.theme.apply(); } catch (_e) {} }, t);
      const got = await judge(p, tag, let_go);
      check(got.theme === t || (!got.theme && t === 'light'), `${tag}: drawn ${t}`, got.theme);
      await ctx.close();
    }
  } finally {
    await br.close();
    await hub.stop();
  }
}

// ---- the app's sheet
for (const form of ['phone', 'tablet']) {
  const run = `${TMPD}/reading-help-steady-${form}`;
  try { await Deno.remove(run, {recursive: true}); } catch (_) {}
  const dev = await startDevice({form, partner: false, headless: true, run});
  try {
    for (const t of ['light', 'dark']) {
      const tag = `app ${form} ${t}`;
      await dev.page.emulateMedia({colorScheme: t});
      await dev.page.addInitScript(x => { try { localStorage.setItem('parseh_theme', x); } catch (_e) {} }, t);
      await dev.page.addInitScript(watch, '#as-reading [data-lang-card="fa"]');
      const let_go = await slow(dev.page);
      await dev.open('/m/settings/reading/');
      const got = await judge(dev.page, tag, let_go);
      check(got.theme === t, `${tag}: drawn ${t}`, got.theme);
      await dev.page.unrouteAll({behavior: 'ignoreErrors'});
    }
  } catch (e) {
    check(false, `${form}: ${e.message}`);
  } finally {
    await dev.close();
    try { await Deno.remove(run, {recursive: true}); } catch (_) {}
  }
}

done();
