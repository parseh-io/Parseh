// SPDX-License-Identifier: GPL-3.0-or-later
// THE APP'S BRIDGE COMES AFTER THE DICTIONARY DOOR'S ROWS (a0.8.8; lib/dictdoor.js, lib/appbridge.js `parseh:bridge`).
// The door shown in a sheet of the app reaches the app through its parent, by ParsehBridge.app() alone; the bridge's
// script is added to the page by lib/parseh.js and nothing waits for it.  A row drawn before it (Dehkhoda's, and any
// other of kind "capture") said "needs a newer Parseh app" and never corrected itself.  Here the frame's own
// lib/appbridge.js is HELD until the row is drawn, then let through, on tests/dictdoor_harness.py's fixtures:
//   - in the app mode, a phone's form and a tablet's, light and dark: the row corrects itself, its press asks the
//     parent's stand-in for the word, and a kept answer's "Read again" comes with the bridge too
//   - what a press brought is what a later redraw draws
//   - with no app (a browser on the computer) a late bridge changes nothing, and the row is not drawn again
//   - NO REQUEST LEAVES THE COMPUTER: every one off 127.0.0.1 is refused here and counted; no link of the row is pressed
//   deno run --allow-all tests/dictdoor_late_bridge.mjs     (CHROME_BIN, PARSEH_PYTHON; SHOTS=<dir> keeps the screens)
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, helper, onPage, until, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3', SHOTS = Deno.env.get('SHOTS') || '';
const KEY = 'late-bridge-test-key-0123456789abcdefghij';
const TMP = await Deno.makeTempDir({prefix: 'ddlb-'});
await helper('the fixture dictionaries (tests/dictdoor_harness.py fixture)', PY,
             ['tests/dictdoor_harness.py', 'fixture', TMP + '/dicts'], {cwd: ROOT});
const serve = env => startServer({harness: 'tests/dictdoor_harness.py', args: ['serve', '{tree}', '{port}', TMP + '/dicts'],
  ready: '/dictionary/', stdout: 'null', env: {PARSEH_NO_BROWSER: '1', ...env}});
const app = await serve({PARSEH_APP: 'android', PARSEH_APP_KEY: KEY, PARSEH_APP_NAME: 'Test device'});
const plain = await serve({});
const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [], off = [];
const ROW = '[data-dd-online="dehkhoda"]';
const door = (srv, w) => `${srv.base}/dictionary/fa/?q=${encodeURIComponent(w)}`;
const row = fr => fr.evaluate(s => { const e = document.querySelector(s); return e && {
  bridge: !!window.ParsehBridge, need: (e.querySelector('[data-dd-need]') || {}).textContent || '', ask: !!e.querySelector('[data-dd-ask]'),
  again: !!e.querySelector('[data-dd-again]'), text: e.querySelector('[data-dd-online-body]').innerText.replace(/\s+/g, ' ')}; }, ROW);
const soon = (fn, what) => until(fn, what, {ms: 6000}).then(() => true, () => false);

// a page whose bridge is held: `held(frame)` says which frame's; let() lets it through
async function page(srv, opts, theme, held) {
  const ctx = await br.newContext(opts);
  await ctx.addCookies([{name: 'parseh_app_key', value: KEY, url: srv.base}]);
  await ctx.addInitScript(t => { try { localStorage.setItem('parseh_theme', t); } catch (_e) { /* no storage */ } }, theme);
  await ctx.route(u => u.hostname !== '127.0.0.1', r => { off.push(r.request().url()); return r.abort(); });
  const p = await ctx.newPage();
  p.on('pageerror', e => errs.push(e.message));
  let open = () => {}, gate = Promise.resolve();
  await ctx.route('**/lib/appbridge.js', async r => { if (held(r.request().frame(), p)) await gate; await r.continue().catch(() => {}); });
  return {ctx, p, hold: () => { gate = new Promise(res => { open = res; }); }, let: () => open()};
}
try {
  let n = 0;
  for (const [form, opts] of [['phone', {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true}],
                              ['tablet', {viewport: {width: 820, height: 1180}, isMobile: true, hasTouch: true}]])
    for (const theme of ['light', 'dark']) {
      const tag = `${form} ${theme}`, word = 'قلمک' + 'اآبپتث'[n++];              // invented: nothing kept of it before
      const {ctx, p, hold, let: go} = await page(app, opts, theme, (f, pg) => f !== pg.mainFrame());
      // the page under the sheet: it has the app's object, which reads "no such word" and says what it was asked
      await p.goto(app.base + '/dictionary/');
      await p.evaluate(() => {
        window.asked = [];
        window.ParsehApp = {onlineDictionary: {lookUp: (key, q) => { window.asked.push([key, q]);
          return Promise.resolve({state: 'absent', source: key, word: q, content: null,
                                  url: 'https://dehkhoda.ut.ac.ir/en/dictionary/' + encodeURIComponent(q)}); }}};
      });
      const frame = async () => {
        hold();
        await p.evaluate(src => { document.querySelectorAll('iframe').forEach(f => f.remove());
          const f = document.createElement('iframe'); f.src = src; f.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;z-index:9999;border:0';
          document.body.appendChild(f); }, door(app, word) + '&frame=sheet');
        const fr = await (await p.waitForSelector('iframe')).contentFrame();
        await fr.waitForSelector(ROW + ' [data-dd-online-body] *', {timeout: 60000});
        return fr;
      };
      let fr = await frame(), r = await row(fr);
      check(!r.bridge && /needs a newer Parseh app/.test(r.need) && !r.ask, `${tag}: the row is drawn before the bridge (the delay is real)`, JSON.stringify(r));
      go();
      await onPage(fr, () => !!window.ParsehBridge, null, `${tag}: the frame's bridge`);
      const right = await soon(async () => (await row(fr)).ask, 'the look-up button');
      r = await row(fr);
      check(right && !r.need, `${tag}: the bridge there, the row offers the look-up and says no newer app is needed`, JSON.stringify(r));
      check(await fr.evaluate(() => document.documentElement.getAttribute('data-theme')) === theme, `${tag}: drawn ${theme}`);
      if (SHOTS) await p.screenshot({path: `${SHOTS}/late-bridge-${form}-${theme}.png`});
      if (right) {
        await fr.locator(ROW + ' [data-dd-ask]').tap();
        await soon(async () => (await row(fr)).again, 'the answer');
        check(JSON.stringify(await p.evaluate(() => window.asked)) === JSON.stringify([['dehkhoda', word]]), `${tag}: the press asks the app for the word, once`);
      } else check(false, `${tag}: the press asks the app for the word, once`, 'no button to press');
      const said = (await row(fr)).text;
      await fr.evaluate(s => document.querySelector(s).dispatchEvent(new Event('dd-redraw')), ROW);
      check(right && /no entry/i.test(said) && (await row(fr)).text === said, `${tag}: a redraw draws what the press brought`, JSON.stringify([said, (await row(fr)).text]));
      // the same word again: its answer is kept, and the button to read it again needs the app
      if (right) {
        fr = await frame(); r = await row(fr);
        check(!r.bridge && !r.again && r.text.length > 0, `${tag}: the kept answer drawn before the bridge, with no "Read again"`, JSON.stringify(r));
        go();
        check(await soon(async () => (await row(fr)).again, 'Read again'), `${tag}: "Read again" comes with the bridge`, JSON.stringify(await row(fr)));
      } else check(false, `${tag}: "Read again" comes with the bridge`, 'nothing was kept');
      go();
      await ctx.close();
    }
  // NO APP: the bridge comes late there too, says there is none, and the row stays the very one that was drawn
  for (const theme of ['light', 'dark']) {
    const {ctx, p, hold, let: go} = await page(plain, {viewport: {width: 1280, height: 900}}, theme, () => true);
    hold();
    await p.goto(door(plain, 'قلمک'), {waitUntil: 'commit'});
    await p.waitForSelector(ROW + ' [data-dd-need]', {timeout: 60000});
    const before = await row(p);
    await p.evaluate(s => { document.querySelector(s + ' [data-dd-need]').mine = true; }, ROW);
    go();
    await onPage(p, () => !!window.ParsehBridge, null, `computer ${theme}: the bridge`);
    const after = await row(p), same = await p.evaluate(s => document.querySelector(s + ' [data-dd-need]').mine === true, ROW);
    check(!before.bridge && /Parseh link extension/.test(before.need) && after.text === before.text && same,
          `computer ${theme}: with no app a late bridge changes nothing and the row is not drawn again`, JSON.stringify([before, after, same]));
    await ctx.close();
  }
  check(!errs.length, 'no page error', JSON.stringify(errs));
  check(!off.length, 'no request off the computer', JSON.stringify(off));
} finally {
  await br.close();
  await app.stop();
  await plain.stop();
  await Deno.remove(TMP, {recursive: true});
}
done();
