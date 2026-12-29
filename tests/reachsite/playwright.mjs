// SPDX-License-Identifier: GPL-3.0-or-later
/* WHICH FUNCTIONS OF A PAGE'S SCRIPTS A SUITE RAN (a0.8.8, T3; tests/reach.py reads it).

   A script of the toolbox is loaded by nearly every page, so "who opened lib/jobs.js" names nearly every suite.  When a
   run records (tests/run_browser.py --reach) the suites' own import of Playwright is this file, by an import map: it is
   Playwright, and each page it opens has Chromium's own coverage on (Profiler, one count a function).  What ran is
   written into PARSEH_REACH_OUT/js-<n>.jsonl, a line for each script and each look: {path, length, fns: [[start, end,
   ran, name]]}, offsets in the script as served.  A look every second, before a page goes elsewhere, and before it is
   closed.  A page Playwright did not open here (a device's own browser), a worker and a script written in a page are
   not seen: tests/reach.py then goes by who opened the file, as it does for a style. */
import * as real from 'npm:playwright-core@1.52.0';
export * from 'npm:playwright-core@1.52.0';

const OUT = Deno.env.get('PARSEH_REACH_OUT');
const file = OUT && `${OUT}/js-${Deno.pid}.jsonl`;
const known = new Map();                                  // path + length -> Map(start-end -> 0 | 1)
const watched = new Map();                                // page -> its look()

function put(script) {
  let path;
  try { const u = new URL(script.url); if (!/^https?:$/.test(u.protocol)) return; path = u.pathname; } catch (_) { return; }
  if (!path.endsWith('.js')) return;
  let length = 0;
  for (const f of script.functions) for (const r of f.ranges) length = Math.max(length, r.endOffset);
  const key = path + ' ' + length, had = known.get(key) || known.set(key, new Map()).get(key), fns = [];
  for (const f of script.functions) {
    const r = f.ranges[0], at = r.startOffset + '-' + r.endOffset, ran = r.count > 0 ? 1 : 0;
    if ((had.get(at) ?? -1) >= ran) continue;
    had.set(at, ran);
    fns.push([r.startOffset, r.endOffset, ran, f.functionName]);
  }
  if (fns.length) Deno.writeTextFileSync(file, JSON.stringify({path, length, fns}) + '\n', {append: true});
}

async function watch(page) {
  if (watched.has(page)) return watched.get(page).on;
  let s = null;
  const look = async () => {
    if (!s) return;
    try { for (const r of (await s.send('Profiler.takePreciseCoverage')).result) put(r); } catch (_) { /* the page is gone */ }
  };
  const start = (async () => {
    try {
      const c = await page.context().newCDPSession(page);
      await c.send('Profiler.enable');
      await c.send('Profiler.startPreciseCoverage', {callCount: false, detailed: false});
      s = c;
    } catch (_) { /* gone already, or no Chromium */ }
  })();
  watched.set(page, {look, on: start});
  const t = setInterval(look, 1000);
  Deno.unrefTimer(t);
  page.on('close', () => { clearInterval(t); watched.delete(page); });
  for (const name of ['goto', 'reload', 'close']) {
    const was = page[name].bind(page);
    page[name] = async (...a) => { await look(); return was(...a); };
  }
  await start;
}

const all = pages => Promise.all(pages.map(p => watched.get(p) && watched.get(p).look()));

function context(c) {
  c.on('page', watch);
  const open = c.newPage.bind(c), close = c.close.bind(c);
  c.newPage = async (...a) => { const p = await open(...a); await watch(p); return p; };
  c.close = async (...a) => { await all(c.pages()); return close(...a); };
  return c;
}

function browser(b) {
  const make = b.newContext.bind(b), page = b.newPage.bind(b), close = b.close.bind(b);
  b.newContext = async (...a) => context(await make(...a));
  b.newPage = async (...a) => { const p = await page(...a); await watch(p); return p; };
  b.close = async (...a) => { await all(b.contexts().flatMap(c => c.pages())); return close(...a); };
  return b;
}

const wrapped = {
  launch: async (...a) => browser(await real.chromium.launch(...a)),
  connectOverCDP: async (...a) => { const b = browser(await real.chromium.connectOverCDP(...a)); b.contexts().forEach(context); return b; },
  launchPersistentContext: async (...a) => { const c = context(await real.chromium.launchPersistentContext(...a)); await Promise.all(c.pages().map(watch)); return c; },
};
export const chromium = !file ? real.chromium : new Proxy(real.chromium, {
  get: (t, k) => wrapped[k] || (typeof t[k] === 'function' ? t[k].bind(t) : t[k]),
});
