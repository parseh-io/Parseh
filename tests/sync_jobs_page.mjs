// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/sync_jobs_page.mjs
//
// A JOB LENT FROM A PAGE (a0.7.0, lane D; lib/jobs.js, lib/syncjobs.py), driven in Chromium.
// Two real installs paired over TLS (tests/sync_harness.py; THE BUILD IS FAKED there by
// SYNC_JOBS_FAKE, and the capabilities set: A can build a PDF, B cannot).  On B, with "send"
// on, a book card's build button is pressed through the real lib/parseh.js: the panel says
// why B cannot and offers "Send to A"; pressed, it follows the job to "done", the page's own
// toast says "built", and the PDF A built is on B's disk.
import { startServer } from './lib/server.mjs';
import { check, done, failed as fail, sleep, until } from './lib/check.mjs';
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const FAKE = {deadline: 20, caps_ttl: 1, timeout: 4, run_seconds: 3};
async function start(name, caps) {
  const srv = await startServer({harness: 'tests/sync_harness.py', args: ['serve', '{tree}', '{port}'],
    env: {SYNC_JOBS_FAKE: JSON.stringify({...FAKE, caps}), PARSEH_PARENT_PID: String(Deno.pid)}});
  return {name, tree: srv.tree, port: srv.port, srv};
}
async function post(inst, route, body) {
  const r = await fetch(`http://127.0.0.1:${inst.port}${route}`, {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})});
  return {status: r.status, j: await r.json()};
}
async function up(inst) {
  await until(async () => { const r = await post(inst, '/settings/api/devices/state'); return r.status === 200 && r.j.this.key; },
              inst.name + ' to answer with its key', {ms: 90000, every: 300});
}
const write = (p, t) => { Deno.mkdirSync(p.replace(/\/[^/]*$/, ''), {recursive: true}); Deno.writeTextFileSync(p, t); };

let browser, A, B;
try {
  A = await start('A', {latex: true, reader: true});
  B = await start('B', {latex: false, reader: true});
  await up(A); await up(B);
  const offer = (await post(A, '/settings/api/devices/pair-start')).j;
  const paired = await post(B, '/settings/api/devices/pair-enter',
    {code: offer.said, address: `127.0.0.1:${A.port}`, fingerprint: offer.fingerprint});
  check(paired.status === 200, 'B paired with A');
  write(`${B.tree}/config/sync/jobs-switches.json`, JSON.stringify({send: true}));
  write(`${A.tree}/config/sync/jobs-switches.json`, JSON.stringify({accept: true}));
  const book = `${B.tree}/root/books/italian/storia`;
  write(`${book}/book.json`, JSON.stringify({title: 'Storia', language: 'italian'}));
  write(`${book}/ch1.tex`, 'Una storia.\n');
  // the server's own lib/, as the toolbox serves it from its root (tests/activity.mjs does the same)
  Deno.symlinkSync(`${root}/lib`, `${B.tree}/root/lib`);
  // a card as the library page draws it (lib/make_index.py), on a page that loads lib/parseh.js -- and, as a reader
  // does, Parseh's own stylesheet (the page's colours, light and dark) and a right-to-left page (a Persian reader):
  // the panel is measured in both themes against them (a0.8.7: it once had dark ink on a dark page, set right to left)
  write(`${B.tree}/root/books/cards.html`, '<!doctype html><html dir="rtl"><meta charset="utf-8"><title>cards</title>' +
    '<link rel="stylesheet" href="/lib/parseh.css"><script src="/lib/parseh.js"></script><body><div class="card">Storia ' +
    '<button type="button" class="card-build" data-build="/books/italian/storia/__build" ' +
    'data-what="Storia">Build</button></div></body>');

  browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN')});
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  const T0 = Date.now(), trail = [];
  let reloads = 0;
  page.on('framenavigated', f => { if (f === page.mainFrame()) reloads++; });
  page.on('request', q => { if (/__jobs|__build/.test(q.url())) trail.push('>' + ((Date.now() - T0) / 1000).toFixed(1) + ' ' + q.url().replace(/^.*\//, '')); });
  page.on('response', r => { if (/__jobs|__build/.test(r.url())) r.text().then(t => trail.push('<' + ((Date.now() - T0) / 1000).toFixed(1) + ' ' + t.slice(0, 60)), () => {}); });
  page.on('response', r => { if (r.status() >= 400 && !(r.status() === 409 && /__build$/.test(r.url()))) errors.push(r.status() + ' ' + r.url()); });
  const res = await page.goto(`http://localhost:${B.port}/books/cards.html`);
  check(res && res.status() === 200, 'the page with the card is served: ' + (res && res.status()));
  await until(() => page.evaluate(() => !!window.ParsehJobs), 'lib/jobs.js loaded beside lib/parseh.js',
              {ms: 15000, show: async () => errors.join(' / ')});
  await page.click('button.card-build');
  const panel = page.locator('.pj-panel');
  await panel.waitFor({timeout: 20000});
  const said = await panel.innerText();
  check(/LaTeX/.test(said), 'the panel says why B cannot: ' + said.replace(/\s+/g, ' '));
  // READABLE IN BOTH THEMES, AND LEFT TO RIGHT: its ink against its ground at least 4.5:1, its words at the start
  for (const theme of ['light', 'dark']) {
    await page.evaluate(t => document.documentElement.setAttribute('data-theme', t), theme);
    const m = await panel.evaluate(el => {
      const cs = getComputedStyle(el), rgb = s => (s.match(/[\d.]+/g) || []).slice(0, 3).map(Number);
      const lum = c => { const [r, g, b] = c.map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
        return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
      const a = lum(rgb(cs.color)), b = lum(rgb(cs.backgroundColor));
      // where its WORDS start: the last line of its sentence (a short line shows the side it is set to; a box does not)
      const r = document.createRange(); r.selectNodeContents(el.querySelector('p'));
      const lines = [...r.getClientRects()], last = lines[lines.length - 1];
      return {ratio: (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05), color: cs.color, bg: cs.backgroundColor,
              dir: cs.direction, gap: last ? last.left - el.getBoundingClientRect().left : 999};
    });
    check(m.ratio >= 4.5, `${theme}: the panel's ink reads on its ground (${m.ratio.toFixed(1)}:1, ${m.color} on ${m.bg})`);
    check(m.dir === 'ltr' && m.gap < 40, `${theme}: its words left to right at the start in a right-to-left page (${m.dir}, ${Math.round(m.gap)} px in)`);
  }
  await page.evaluate(() => document.documentElement.removeAttribute('data-theme'));
  const send = panel.locator('button.pj-go');
  check((await send.count()) === 1 && /Send to /.test(await send.innerText()), 'one "Send to <partner>" button');
  await send.click();
  const seen = new Set();
  const t0 = Date.now();
  let pdf = false;
  while (Date.now() - t0 < 90000) {
    const t = await panel.isVisible() ? (await panel.locator('.pj-say').innerText().catch(() => '')) : '';
    if (t) seen.add(t.replace(/:.*$/, ''));
    try { pdf = Deno.statSync(`${book}/storia.pdf`).isFile; } catch (e) { pdf = false; }
    if (pdf && (reloads > 1 || (seen.has('done') && trail.some(t => /^<.* \{"state": "done"/.test(t))))) break;
    await sleep(250);
  }
  if (Deno.env.get('JOBS_TRAIL')) console.log(trail.join('\n'));
  console.log('  the panel said:', [...seen].join(' | '));
  console.log('  __build/status:', JSON.stringify(await (await fetch(`http://127.0.0.1:${B.port}/books/italian/storia/__build/status`)).json()).slice(0, 400));
  check([...seen].some(s => /^on /.test(s)), 'the panel said "on <partner>"');
  // the card's build reloads the library page 0.9 s after its own poll says "done" (parseh.js
  // cardBuild), which may come before the panel's next look: either shows the end
  check(seen.has('done') || reloads > 1, 'the panel said "done", or the page reloaded on "done"');
  check(pdf && Deno.readTextFileSync(`${book}/storia.pdf`).startsWith('%PDF-1.5 built by'), "A's PDF is on B");
  // (the reload is cardBuild's answer to its own poll saying "done", so either proves it)
  check(reloads > 1 || trail.some(t => /^<.* \{"state": "done"/.test(t)),
        "the page's own poll of __build/status heard \"done\"");
  check(errors.length === 0, 'no error in the page: ' + errors.join(' / '));
} catch (e) {
  fail(String(e && e.stack || e));
} finally {
  if (browser) await browser.close();
  for (const i of [A, B]) if (i) await i.srv.stop().catch(e => fail(String(e && e.message || e)));
}
done();
