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
            {harness, build, args, ready}   one of tests/ harnesses (tests/lib/server.mjs): t.srv, with srv.restart()
   In `t`: page, base, get(path), post(path, body), until(what, () => is it so), eq, ok, has.  `until` waits for a state of
   the page or of the server; there is no wait for a time.  A journey runs alone, one after another: it is the only
   kind here that the computer's load can slow, and it has no limit shorter than 30 seconds. */
import { chromium } from 'npm:playwright-core@1.52.0';
import { startDevice, FORMS } from '../lib/applaunch.mjs';
import { startServer } from '../lib/server.mjs';
import { until } from '../lib/check.mjs';
import { checker } from './stage.mjs';

export const JOURNEYS = [];
const current = {file: ''};
export const journey = (name, opts, fn) => JOURNEYS.push({file: current.file, name, opts, fn});

async function play({opts, fn}) {
  const out = [], t = checker(out), errors = [], ends = [];
  try {
    if (opts.install === 'app') {
      const dev = t.dev = await startDevice({form: opts.form || 'phone', tree: 'seeded', headless: true, limits: false});
      ends.push(() => dev.close());
      t.base = dev.base; t.page = dev.page;
    } else {
      const srv = t.srv = await startServer({ms: 90000, ...opts.install});
      ends.push(() => srv.stop());
      t.base = srv.base;
      const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
      ends.push(() => browser.close());
      t.page = await (await browser.newContext({viewport: {width: 1280, height: 800}})).newPage();
    }
    t.page.on('pageerror', e => errors.push(String(e)));
    t.page.setDefaultTimeout(30000);
    const key = t.dev ? {cookie: 'parseh_app_key=' + t.dev.key} : {};
    const ask = async (path, more) => { const r = await fetch(t.base + path, {...more, headers: {...key, ...(more && {'Content-Type': 'application/json'})}}); if (!r.ok) throw Error(`${path}: ${r.status}`); return r.json(); };
    t.get = path => ask(path);
    t.post = (path, body) => ask(path, {method: 'POST', body: JSON.stringify(body)});
    t.until = (what, is, arg) => until(typeof is === 'function' && is.length === 0 && !arg ? is : () => t.page.evaluate(is, arg), what, {ms: 30000, every: 50});
    await fn(t);
    t.eq(errors, [], 'the page threw no error');
  } catch (e) { out.push({name: 'the journey came to its end', ok: false, seen: String(e.stack || e).slice(0, 1500)}); }
  for (const end of ends.reverse()) try { await end(); } catch (e) { out.push({name: 'everything stopped, and the checkout is as it was', ok: false, seen: String(e).slice(0, 800)}); }
  return out;
}

export { current, play };
