// SPDX-License-Identifier: GPL-3.0-or-later
/* A JOURNEY (a0.8.8, kind C): a real server, a real browser, one path of a person's through both.  Internal: under
   tests/, which no release carries.

     import { journey } from '../journey.mjs';
     journey('kit: the system ends Parseh in the middle', {install: 'app', form: 'phone'}, async t => { ... });

     python3 tests/smart/run.py --journeys [words]

   WHAT BELONGS HERE is only what neither a function nor a page alone can see: that the parts are joined, and what
   becomes of the one when the other is killed, silent or gone.  A journey asks little on its way: whether each part it
   passes through answered.  What the page draws then, in every form and language, is a page test's; what the rule says
   is a function's.  There are a few dozen of these, not hundreds.

   install: 'app'    the launcher's device (tests/lib/applaunch.mjs): t.dev, with dev.killBySystem(), background(), turn()
            (limits: true for a device that is paired: without them it has no name of its own to be known by)
            device: async () => ({tree, partner, run, env, partnerEnv})   startDevice's own words, for a tree laid first or a
            paired computer beside it
            {harness, build, args, ready}   one of tests/ harnesses (tests/lib/server.mjs): t.srv, with srv.restart()
   scene: 'words/pair'  in place of install: a scene of scenes/*.py behind a real server (house.py), in the browser of `form`
            ('desk', 'mobile', or one of the app's): t.scene is what the scene noted; open: true opens what it opens.
            await t.off()     the computer is switched off: its port refuses        await t.silent()   it answers nothing
            await t.on()      it is there again, over the same files
            await t.worker()  the page's own service worker is at work, and holds the page
   engine: 'firefox'  with a scene or a harness: the same journey in Firefox (which one: tests/lib/firefox_webdriver.mjs; geckodriver, headless; firefox.mjs), for
            what an engine does its own way.  t.page there has goto, evaluate, click, tap, fill, url
   run: [a program of tests/, its words]     no page at all: t.said is the JSON of its last line, t.printed the others
   In `t`: page (dev.page on the device), base, get(path), post(path, body), until(what, () => is it so), eq, ok, has.  `until` waits for a state of
   the page or of the server; there is no wait for a time.
     notRun(why)  what cannot be asked on this computer (no translator, no dictionary): said at the end of the run, NOT RUN HERE
                  (a whole journey that needs what is not here: the option without: 'why', and nothing is opened for it)
     open(path)   the page opened            press(sel)   a tap or a click, on a page AT REST: loaded, with every question
     rest()       the page at rest           it asked answered (never a page that a late answer may still change under
                                             the hand: which of the two came first would be the computer's load to say)
   Every step of a journey is one a person can take, from a state a person can be in: nothing is written into the
   browser's stores by hand.  A red says what the page and the server were doing.  A journey runs alone, one after another: it is the only
   kind here that the computer's load can slow, and it has no limit shorter than 30 seconds. */
import { chromium } from 'npm:playwright-core@1.52.0';
import { startDevice, FORMS } from '../lib/applaunch.mjs';
import { startServer } from '../lib/server.mjs';
import { until } from '../lib/check.mjs';
import { firefox } from './firefox.mjs';
import { noFirefox } from '../lib/firefox_webdriver.mjs';
import { checker, FORMS as SIZES } from './stage.mjs';

export const JOURNEYS = [];
const current = {file: ''};
export const journey = (name, opts, fn) => JOURNEYS.push({file: current.file, name, opts, fn});

/* WHAT THE PAGE WAS DOING: every navigation, request, answer and line of the console with its second, said when a journey
   stops, with what the page shows and what the server printed. */
const open = new WeakMap();                    // the questions of each page that wait for their answer
function watch(page, note) {
  if (open.has(page)) return;
  const waiting = new Set();
  open.set(page, waiting);
  // (a question the server keeps open until something changes is no answer still to come; and of a writing the browser
  //  says that it was answered, and where nobody reads the answer's words it never says that it was finished; so too of a refusal)
  page.on('request', r => { if (!/[?&]after=/.test(r.url())) waiting.add(r); });
  page.on('response', r => { if (r.request().method() !== 'GET' || r.status() >= 400) waiting.delete(r.request()); });
  for (const e of ['requestfinished', 'requestfailed']) page.on(e, r => waiting.delete(r));
  page.on('framenavigated', f => { if (f === page.mainFrame()) for (const r of waiting) if (r.frame() === f && !r.isNavigationRequest()) waiting.delete(r); });
  const name = r => r.method() + ' ' + r.url().replace(/^https?:\/\/[^/]+/, '');
  page.on('request', r => note('asked     ' + name(r)));
  page.on('requestfinished', r => note('answered  ' + name(r)));
  page.on('requestfailed', r => note('failed    ' + name(r) + ' ' + ((r.failure() || {}).errorText || '')));
  page.on('framenavigated', f => f === page.mainFrame() && note('THE PAGE IS ' + f.url()));
  page.on('console', m => /error|warning/.test(m.type()) && note('console   ' + m.text().slice(0, 300)));
}
async function doing(t, seen) {
  const p = t.dev ? t.dev.page : t.page, now = p ? await Promise.race([p.evaluate(() => ({at: location.href, state: document.readyState, stored: {...localStorage}, shows: document.body.innerText.slice(0, 400)})).catch(e => 'the page says nothing: ' + e),
                                           new Promise(r => setTimeout(r, 5000, 'the page did not say what it shows in 5 s'))]) : 'no page';
  return '\n   THE PAGE NOW: ' + JSON.stringify(now) + '\n   BEFORE THAT:\n     ' + seen.slice(-60).join('\n     ') +
    '\n   THE SERVER SAID:\n' + ((t.srv && t.srv.log && t.srv.log()) || '(not kept)').slice(-1500);
}

const KEY = 'smart-test-key-0123456789abcdefghijklmnopqrs';          // door.py's
async function play({opts, fn}) {
  let quiet = false;
  const out = [], t = checker(out), errors = [], ends = [], t0 = performance.now(), seen = [];
  out.notRun = [];
  t.notRun = why => { out.notRun.push(String(why)); };
  if (opts.without) { t.notRun(opts.without); return out; }
  if (opts.engine === 'firefox' && noFirefox()) { t.notRun(noFirefox()); return out; }
  const note = x => seen.push(((performance.now() - t0) / 1000).toFixed(2) + ' s  ' + x);
  try {
    if (opts.install === 'app') {
      const dev = t.dev = await startDevice({form: opts.form || 'phone', tree: 'seeded', headless: true, limits: false, ...(opts.device ? await opts.device() : {})});
      ends.push(() => dev.close());
      t.base = dev.base; t.page = dev.page;
    } else if (opts.run) {                       // a program and no page: its last line is what it says, as JSON
      const tree = await Deno.makeTempDir({prefix: 'run-'});
      ends.push(() => Deno.remove(tree, {recursive: true}));
      const r = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args: opts.run.map(a => a.replace('{tree}', tree)), cwd: new URL('../..', import.meta.url).pathname}).output();
      const lines = new TextDecoder().decode(r.stdout).trim().split('\n'), last = lines.pop();
      try { t.said = JSON.parse(last); } catch (_) { throw Error('the program did not say: ' + [...lines, last].join('\n').slice(-1500) + new TextDecoder().decode(r.stderr).slice(-1500)); }
      t.printed = lines.join('\n');
      await fn(t);
      for (const end of ends) await end();
      return out;
    } else if (opts.scene) {
      const f = SIZES[opts.form || 'desk'], srv = t.srv = await startServer({harness: 'tests/smart/house.py', args: ['{tree}', '{port}', opts.scene], ready: '/__ready', ms: 90000});
      ends.push(() => srv.stop());
      t.base = srv.base;
      const said = t.scene = JSON.parse(await Deno.readTextFile(srv.tree + '/journey.json'));
      const mobile = said.app || opts.form === 'mobile', cookies = {parseh_mode: mobile ? 'mobile' : 'browser', ...(said.app ? {parseh_app_key: KEY} : {})};
      t.key = said.app ? {parseh_app_key: KEY} : {};
      if (opts.engine === 'firefox') { t.page = await firefox({base: t.base, size: f, cookies, ends, open, note}); }
      else {
      const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
      ends.push(() => browser.close());
      const ctx = await browser.newContext({viewport: {width: f.w, height: f.h}, deviceScaleFactor: f.dsf, isMobile: !f.mouse, hasTouch: !f.mouse, ...(f.ua ? {userAgent: f.ua} : {})});
      await ctx.addCookies(Object.entries(cookies).map(([name, value]) => ({name, value, url: t.base})));
      t.page = await ctx.newPage();
      }
      t.touch = !f.mouse;
      t.off = () => srv.down();
      t.silent = () => { quiet = true; return srv.pause(); };
      t.on = () => { if (!quiet) return srv.up(); quiet = false; return srv.resume(); };
    } else {
      const srv = t.srv = await startServer({ms: 90000, ...opts.install});
      ends.push(() => srv.stop());
      t.base = srv.base;
      if (opts.engine === 'firefox') t.page = await firefox({base: t.base, size: SIZES[opts.form || 'desk'], cookies: {}, ends, open, note});
      else {
      const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
      ends.push(() => browser.close());
      t.page = await (await browser.newContext({viewport: {width: 1280, height: 800}})).newPage();
      }
    }
    t.page.on('pageerror', e => { errors.push(String(e)); note('the page threw: ' + e); });
    const page = () => { const p = t.dev ? t.dev.page : t.page; watch(p, note); return p; };
    page();
    t.rest = async () => {
      let calm = 0;                              // at rest twice running: what an answer made the page ask is asked by then
      await t.until('the page at rest (loaded, all it asked answered)', async () => {
        const p = page(), done = await p.evaluate(() => new Promise(r => requestAnimationFrame(() => setTimeout(() => r(document.readyState === 'complete'), 0))));
        calm = done && !open.get(p).size ? calm + 1 : 0;
        return calm > 1 || (() => { throw Error('waits for ' + ([...open.get(p)].map(r => r.method() + ' ' + r.url()).join(', ') || 'the page to be loaded')); })();
      });
    };
    t.open = async path => { await page().goto(t.base + path); await t.rest(); };
    t.press = async sel => { await t.rest(); note('PRESSED   ' + sel); await (t.dev || t.touch ? page().tap(sel) : page().click(sel)); };
    t.page.setDefaultTimeout(30000);
    const key = t.dev ? {cookie: 'parseh_app_key=' + t.dev.key} : t.key && t.key.parseh_app_key ? {cookie: 'parseh_app_key=' + KEY} : {};
    t.worker = () => t.until('the page\'s service worker at work', () => page().evaluate(() => navigator.serviceWorker && navigator.serviceWorker.ready.then(() => !!navigator.serviceWorker.controller)));
    const ask = async (path, more) => { const r = await fetch(t.base + path, {...more, headers: {...key, ...(more && {'Content-Type': 'application/json'})}}); if (!r.ok) throw Error(`${path}: ${r.status}`); return r.json(); };
    t.get = path => ask(path);
    t.post = (path, body) => ask(path, {method: 'POST', body: JSON.stringify(body)});
    t.until = (what, is, arg) => until(typeof is === 'function' && is.length === 0 && !arg ? is : () => t.page.evaluate(is, arg), what, {ms: 30000, every: 50});
    if (opts.open) await t.open(opts.open === true ? t.scene.open : opts.open);
    await fn(t);
    t.eq(errors, [], 'the page threw no error');
  } catch (e) { out.push({name: 'the journey came to its end', ok: false, seen: String(e.stack || e).slice(0, 1500) + await doing(t, seen)}); }
  for (const end of ends.reverse()) try { await end(); } catch (e) { out.push({name: 'everything stopped, and the checkout is as it was', ok: false, seen: String(e).slice(0, 800)}); }
  return out;
}

export { current, play };
