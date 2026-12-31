// SPDX-License-Identifier: GPL-3.0-or-later
/* THE LIST OF SOUNDS' ROW IN THE APP'S SETTINGS SHEET (a0.8.5, more Persian sounds): Settings → Reading help, Persian,
   "Sounds of words the dictionary lacks · KaamelDict" -- driven through the launcher's harness (tests/lib/applaunch.mjs)
   on a phone and a tablet, by touch, light and dark, in each of its states:

     * to get: the size the pinned file has (lib/soundlist.py's plan), a Get; Get opens the sheet and asks the server
       for {code: fa, key: fa.kaamel} (answered here: nothing is fetched);
     * getting: while the server's job runs (its state put into the status answer), "getting…" and no button;
     * here: a built list (tests/small's words of the real one, made as long as the whole one is) in the device's dict/, its
       size and a Remove; Remove asks first, then takes it away, and the row is to get again.
   On the computer's Reading help page (app mode off) the same row with the file, before and after.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_sound_row.mjs
     (SHOTS=<dir> for the pictures) */
import { startDevice, ROOT, PY } from './lib/applaunch.mjs';
import { check, until, sleep, done, scrollTopIntoView } from './lib/check.mjs';

const SHOTS = Deno.env.get('SHOTS') || '';
const TMPD = Deno.env.get('TMPDIR') || '/tmp';
async function waitFor(p, fn, arg, ms = 15000) {
  try { await p.waitForFunction(fn, arg, {timeout: ms}); return true; } catch (_) { return false; }
}
async function tap(p, sel) {
  // scrollIntoView moves nothing in the emulated app form: the shared scrollTop way (tests/lib/check.mjs)
  const el = await p.$(sel);
  if (!el) throw Error('nothing to tap: ' + sel);
  await el.evaluate(scrollTopIntoView);
  await sleep(80);
  const r = await el.evaluate(e => { const b = e.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height}; });
  if (!r || !r.w) throw Error('nothing to tap: ' + sel);
  await p.touchscreen.tap(r.x + r.w / 2, r.y + r.h / 2);
  await sleep(300);
}
async function themed(p, dark) {
  await p.emulateMedia({colorScheme: dark ? 'dark' : 'light'});
  await p.evaluate(d => { if (window.Parseh && Parseh.theme) Parseh.theme.set(d ? 'dark' : 'light');
    else document.documentElement.setAttribute('data-theme', d ? 'dark' : 'light'); }, dark);
  await sleep(200);
}
async function rowShot(p, sel, name) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await p.evaluate(s => document.querySelector(s).scrollIntoView({block: 'center'}), sel);
  await sleep(150);
  await p.screenshot({path: `${SHOTS}/${name}.png`});
}
const ROW = '[data-item="sounds:fa.kaamel"]';
const rowOf = p => p.evaluate(s => {
  const li = document.querySelector(s);
  if (!li) return null;
  const r = li.getBoundingClientRect();
  return {text: li.textContent.replace(/\s+/g, ' ').trim(), get: !!li.querySelector('[data-get]'), drop: !!li.querySelector('[data-drop]'),
          busy: !!li.querySelector('.as-progress'), inside: r.left >= 0 && r.right <= innerWidth + 0.5,
          wide: document.documentElement.scrollWidth > innerWidth + 1};
}, ROW);
const MB = t => { const m = /([\d.]+)\s*MB/.exec(t || ''); return m ? parseFloat(m[1]) : 0; };

// the list, with its few words and the length lib/languages.json says the whole one has when it is built
const PARTS = `${TMPD}/app-sound-row-parts`, REAL = `${PARTS}/dict/fa.sounds.kaamel.db`;
try { await Deno.remove(PARTS, {recursive: true}); } catch (_) {}
const laid = await new Deno.Command(PY, {args: ['tests/smallparts.py', 'lay', PARTS], cwd: ROOT}).output();
if (!laid.success) throw Error('the small parts could not be made: ' + new TextDecoder().decode(laid.stderr).slice(-600));
const KEPT = JSON.stringify(JSON.parse(await Deno.readTextFile(`${ROOT}/lib/languages.json`))).match(/"key":"kaamel"[^}]*?"kept":(\d+)/);
if (!KEPT) throw Error('lib/languages.json says no length for the built list');
await Deno.truncate(REAL, +KEPT[1]);
const realMB = +KEPT[1] / 1e6;

for (const form of ['phone', 'tablet']) {
  console.log(`\nthe app, ${form}`);
  const run = `${TMPD}/app-sound-row-${form}`;
  try { await Deno.remove(run, {recursive: true}); } catch (_) {}
  // the device's server reads a dict/ of its tree only where one is there when it starts (tests/app_reading_pairs.mjs):
  // the tree made first, as startDevice would make it, with its dict/
  const b = await new Deno.Command(PY, {args: ['tests/app_device.py', 'build', run + '/device', 'seeded'], cwd: ROOT, stdout: 'null'}).output();
  if (!b.success) throw Error('the device tree could not be made: ' + new TextDecoder().decode(b.stderr).slice(-600));
  await Deno.mkdir(run + '/device/dict', {recursive: true});
  const dev = await startDevice({form, partner: false, headless: true, run});
  try {
    const dict = dev.tree + '/dict';
    try { await Deno.remove(dict + '/fa.sounds.kaamel.db'); } catch (_) {}
    let getting = false;
    const asked = [];
    await dev.page.route('**/lookup/api/getsounds', r => { asked.push(r.request().postDataJSON());
      return r.fulfill({status: 200, contentType: 'application/json', body: '{"ok":true}'}); });
    await dev.page.route('**/lookup/api/status', async r => {
      const res = await r.fetch(); const j = await res.json();
      if (getting) { j.jobs = j.jobs || {}; j.jobs.sounds = {'fa.kaamel': {state: 'running', said: '3.1 MB of 10 MB'}}; }
      return r.fulfill({response: res, json: j});
    });
    const open = async () => {
      await dev.open('/m/settings/reading/');
      await waitFor(dev.page, () => document.querySelector('#as-reading [data-lang-card="fa"]'), null, 20000);
      if (!(await dev.page.evaluate(() => document.querySelector('[data-lang-card="fa"]').open)))
        await tap(dev.page, '[data-lang-card="fa"] > summary');
      await waitFor(dev.page, s => !!document.querySelector(s), ROW, 10000);
      await sleep(300);
    };
    // to get
    await open();
    let r = await rowOf(dev.page);
    console.log('  RAW to get: ' + JSON.stringify(r));
    check(r && /Sounds of words the dictionary lacks/.test(r.text) &&
          /KaamelDict/.test(r.text) && MB(r.text) > 5 && r.get && !r.drop, `${form}: to get -- the row names the list, its size, a Get`, r && r.text);
    check(r && Math.abs(MB(r.text) - realMB) / realMB < 0.6,
          `${form}: to get -- the size is the one the list has (${MB(r && r.text)} MB, the built list ${realMB.toFixed(1)} MB)`, r && r.text);
    check(r && r.inside && !r.wide, `${form}: the row inside the screen, nothing sideways`);
    for (const dark of [false, true]) { await themed(dev.page, dark); await rowShot(dev.page, ROW, `app-${form}-${dark ? 'dark' : 'light'}-toget`); }
    await themed(dev.page, false);
    await tap(dev.page, ROW + ' [data-get]');
    // the sheet opens once its room() request is answered: its button waited for, up to 5 s
    const sheetBtn = () => { const b = [...document.querySelectorAll('.dk-sheet button, [role=dialog] button')]
      .find(x => /^(Get|Download|Start)/.test(x.textContent.trim()) && x.offsetParent); return !!b; };
    await waitFor(dev.page, sheetBtn, null, 5000);
    const go = await dev.page.evaluate(() => { const b = [...document.querySelectorAll('.dk-sheet button, [role=dialog] button')]
      .find(x => /^(Get|Download|Start)/.test(x.textContent.trim()) && x.offsetParent); if (b) { b.click(); return b.textContent.trim(); } return ''; });
    try { await until(() => asked.length, 'the server asked for the list', {ms: 5000}); }
    catch (_) { /* no ask in 5 s: the check below is the red, and names what was asked */ }
    check(asked.some(a => a && a.code === 'fa' && a.key === 'fa.kaamel'),
          `${form}: Get asks the server for the list (${go || 'no sheet button'}): ${JSON.stringify(asked)}`);
    // getting
    getting = true;
    await open();
    r = await rowOf(dev.page);
    console.log('  RAW getting: ' + JSON.stringify(r));
    check(r && r.busy && /getting/.test(r.text) && !r.get && !r.drop, `${form}: getting -- "getting…", no button`, r && r.text);
    for (const dark of [false, true]) { await themed(dev.page, dark); await rowShot(dev.page, ROW, `app-${form}-${dark ? 'dark' : 'light'}-getting`); }
    await themed(dev.page, false);
    getting = false;
    // here: the list
    await Deno.copyFile(REAL, dict + '/fa.sounds.kaamel.db');
    await open();
    r = await rowOf(dev.page);
    console.log('  RAW here: ' + JSON.stringify(r));
    check(r && /✓/.test(r.text) && Math.abs(MB(r.text) - realMB) < 0.6 && r.drop && !r.get,
          `${form}: here -- ✓ its size (${MB(r && r.text)} MB, the file ${realMB.toFixed(1)} MB) and a Remove`, r && r.text);
    for (const dark of [false, true]) { await themed(dev.page, dark); await rowShot(dev.page, ROW, `app-${form}-${dark ? 'dark' : 'light'}-here`); }
    await themed(dev.page, false);
    // Remove: asked first, then taken away
    await tap(dev.page, ROW + ' [data-drop]');
    await sleep(400);
    await rowShot(dev.page, ROW, `app-${form}-light-remove-asked`);
    const dlg = await dev.page.evaluate(() => { const d = [...document.querySelectorAll('.dk-sheet, [role=dialog], dialog')].reverse().find(x => x.getClientRects().length && /Remove/.test(x.textContent));
      return d ? d.textContent.replace(/\s+/g, ' ').trim() : ''; });
    check(/Remove/.test(dlg) && /10 MB to download again/.test(dlg), `${form}: Remove asks first: ${dlg.slice(0, 120)}`);
    await dev.page.evaluate(() => { const b = [...document.querySelectorAll('.dk-sheet button, [role=dialog] button, dialog button')]
      .find(x => x.textContent.trim() === 'Remove' && x.getClientRects().length && !x.closest('[data-item]')); if (b) b.click(); });
    await waitFor(dev.page, s => { const li = document.querySelector(s); return li && li.querySelector('[data-get]'); }, ROW, 10000);
    let gone = true;
    try { await Deno.stat(dict + '/fa.sounds.kaamel.db'); gone = false; } catch (_) {}
    r = await rowOf(dev.page);
    check(gone && r && r.get && !r.drop, `${form}: removed -- the file gone, the row to get again`, r && r.text);
    await rowShot(dev.page, ROW, `app-${form}-light-removed`);
    const errs = (dev.notices || []).filter(n => /error|refused/i.test(JSON.stringify(n)));
    check(!errs.length, `${form}: no error said`, JSON.stringify(errs).slice(0, 300));
  } catch (e) {
    check(false, `${form}: ${e.message}`);
  } finally {
    await dev.close();
    try { await Deno.remove(run, {recursive: true}); } catch (_) {}
  }
}

try { await Deno.remove(PARTS, {recursive: true}); } catch (_) {}
done();
