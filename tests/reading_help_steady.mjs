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
import { check, sleep, done } from './lib/check.mjs';

Deno.chdir(ROOT);
const td = new TextDecoder();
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
async function slow(target) {
  await target.route('**/settings/api/glossing**', async r => { await sleep(2000); return r.continue(); });
  await target.route('**/dictionary/api/online?**', async r => { await sleep(1500); return r.continue(); });
}
async function judge(p, tag, card) {
  const filled = await p.waitForFunction(() => document.querySelector('[data-gloss-ladder] .gl-card, [data-gloss-ladder] .gl-none'),
                                         null, {timeout: 20000}).then(() => true, () => false);
  await sleep(800);
  check(filled, `${tag}: the ladder filled (its answer held back 2 s)`);
  const tops = await p.evaluate(() => window.__tops);
  const lo = Math.min(...tops), hi = Math.max(...tops);
  check(tops.length > 0, `${tag}: the Persian card seen`);
  check(tops.length > 0 && hi - lo <= 1, `${tag}: its top never moved once seen (${tops.length} frames, ${lo}–${hi} px)`,
        [...new Set(tops)].slice(0, 8).join(', '));
  const theme = await p.evaluate(() => document.documentElement.getAttribute('data-theme'));
  return {theme, card};
}

// ---- the computer's page
{
  const TMP = await Deno.makeTempDir({prefix: 'parseh-rhsteady-'});
  const out = await new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'build', TMP], stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(td.decode(out.stderr));
  const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const port = l.addr.port; l.close();
  const hub = new Deno.Command(PY, {args: ['tests/glossjob_harness.py', 'serve', TMP, String(port)], stdout: 'null', stderr: 'piped'}).spawn();
  const B = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 300; i++) { try { await (await fetch(B + '/')).text(); break; } catch (_e) { await sleep(300); } }
  const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
  try {
    for (const [w, h] of [[1280, 900], [390, 844]]) for (const t of ['light', 'dark']) {
      const tag = `computer ${w} ${t}`;
      const ctx = await br.newContext({viewport: {width: w, height: h}, colorScheme: t});
      await ctx.addInitScript(watch, '[data-lang-card="fa"]');
      await slow(ctx);
      const p = await ctx.newPage();
      await p.goto(`${B}/settings/reading-help/`);
      // the computer's theme is the computer's preference: set as its button sets it (lib/parseh.js)
      await p.evaluate(x => { try { localStorage.setItem('parseh_theme', x); if (window.ParsehPrefs) ParsehPrefs.themeChanged(x);
        if (window.Parseh && Parseh.theme) Parseh.theme.apply(); } catch (_e) {} }, t);
      const got = await judge(p, tag);
      check(got.theme === t || (!got.theme && t === 'light'), `${tag}: drawn ${t}`, got.theme);
      await ctx.close();
    }
  } finally {
    await br.close();
    try { hub.kill('SIGTERM'); } catch (_e) {}
    await hub.status;
    await Deno.remove(TMP, {recursive: true}).catch(() => {});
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
      await slow(dev.page);
      await dev.open('/m/settings/reading/');
      const got = await judge(dev.page, tag);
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
