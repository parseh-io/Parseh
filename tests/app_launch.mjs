// SPDX-License-Identifier: GPL-3.0-or-later
/* USEFUL FROM THE FIRST SECOND (a0.8.0, the owner: "the app should be useful from the start, we shouldn't have to wait,
   and caching some information is definitely the way to do it"; lib/lastknown.py, serve.py launch_settled, the
   numbers in docs/app.md "The launch").  Run alone: it times a launch.

     deno run --allow-all tests/app_launch.mjs        (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)

   The device (tests/applaunch.mjs: the app mode, a device's limits, a phone upright) with the seeded shelf, an Italian
   Words pack, 40 studio documents with LaTeX drawings, paired with a computer and synced once.  The answers the pages
   ask for at load are HELD (tests/app_device.py, <tree>/hold-answers) as on a device whose start is busy, so whatever
   a page shows meanwhile it had without them.

     F  the first launch, nothing kept: the hub draws no count it was not given (nothing is invented)
     P  the pages opened once with their answers: each is remembered
     W  a second launch, the answers held: the hub's counts, the Words door's languages and the pair's pack, Settings'
        lines and Devices' computers are drawn from what the last launch knew, at once, faded (data-last-known) and,
        where a tap would act on them, not tappable; never "syncing now", never whether a computer can be reached
     R  the answers let go: every page draws this launch's answer in the same place, live again
     L  the LaTeX drawings' cache is the launch's LAST work: it starts after the pages had their content and their
        answers, after the start's steps, with no sync running -- and it still completes (its owners' file repaired);
        and the hub's sync meter, the syncs over, is gone or says what moved, never a line of zeros

   The checks are about order and states, never a tight number of milliseconds. */
import { startDevice } from './applaunch.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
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
const home = Deno.env.get('HOME');
const scratch = home + '/.cache/parseh-tests-tmp/app_launch-' + crypto.randomUUID().slice(0, 8);
await Deno.mkdir(scratch, {recursive: true});
const TL = scratch + '/timeline.jsonl';
const timeline = async () => (await Deno.readTextFile(TL).catch(() => '')).split('\n').filter(Boolean).map(l => JSON.parse(l));

const dev = await startDevice({tree: 'seeded', partner: true, timeline: TL});
const HOLD = dev.tree + '/hold-answers';
const hold = () => Deno.writeTextFile(HOLD, 'held');
const release = () => Deno.remove(HOLD).catch(() => {});
const LATEX = "housekeeping: the LaTeX drawings' cache";
// each page, what its real content is, and whether a last-known drawing of it must be inert
const PAGES = [
  {name: 'the hub', path: '/', content: () => {
    // a count is drawn just before its slot (lib/shelfcounts.js)
    const n = document.querySelector('template[data-hub-count="nbooks"][data-filled]');
    return n && n.previousElementSibling ? n.previousElementSibling.textContent : null;
  }},
  {name: 'the Words door', path: '/words/?all', content: () => {
    const r = document.querySelector('[data-words-page] .wd-langs');
    return r ? r.textContent.replace(/\s+/g, ' ').trim() : null;
  }},
  {name: 'a Words pair', path: '/words/it-en/', inert: true, content: () => {
    const p = document.querySelector('[data-words-page] [data-pack-state]');
    return p ? p.getAttribute('data-pack-state') + ': ' + p.textContent.trim() : null;
  }},
  {name: 'Settings', path: '/m/settings/', content: () => {
    const d = document.querySelector('[data-said="devices"]'), h = document.querySelector('[data-said="backups"]');
    return d && d.textContent && h && h.textContent ? d.textContent + ' | ' + h.textContent : null;
  }},
  {name: 'Devices', path: '/m/settings/devices/', inert: true, content: () => {
    const me = document.querySelector('[data-me] [data-name]'), p = document.querySelector('[data-partners] [data-partner] h3');
    return me && p ? me.textContent + ' | ' + p.textContent : null;
  }},
];
// the contrast of what is drawn faded, in a theme (put on the page as the app's Colours put it), composited as drawn
const fadedContrast = theme => {
  const root = document.documentElement, was = root.getAttribute('data-theme'), bwas = document.body.getAttribute('data-theme');
  root.setAttribute('data-theme', theme);
  if (bwas !== null) document.body.setAttribute('data-theme', theme);
  const rgb = s => { const m = (s || '').match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const v = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return {r: v[0], g: v[1], b: v[2], a: v.length > 3 ? v[3] : 1}; };
  const lum = c => { const f = x => { x /= 255; return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const ratio = (f, b) => { const a = lum(f), c = lum(b); return Math.round((Math.max(a, c) + 0.05) / (Math.min(a, c) + 0.05) * 100) / 100; };
  const mix = (f, b, a) => ({r: a * f.r + (1 - a) * b.r, g: a * f.g + (1 - a) * b.g, b: a * f.b + (1 - a) * b.b});
  const bgEl = e => { for (let n = e; n; n = n.parentElement) { const c = rgb(getComputedStyle(n).backgroundColor);
      if (c && c.a >= 0.99) return [n, c]; } return [null, {r: 255, g: 255, b: 255}]; };
  const out = {n: 0, min: 99, bad: []};
  for (const F of document.querySelectorAll('[data-last-known]')) {
    if (!F.getClientRects().length) continue;
    let op = 1;
    for (let n = F; n; n = n.parentElement) op *= +getComputedStyle(n).opacity;
    const behind = bgEl(F.parentElement)[1];
    for (const e of [F, ...F.querySelectorAll('*')]) {
      if (!e.getClientRects().length || getComputedStyle(e).visibility === 'hidden') continue;
      if (![...e.childNodes].some(t => t.nodeType === 3 && t.textContent.trim())) continue;
      const fg = rgb(getComputedStyle(e).color), [bn, bc] = bgEl(e);
      // the mark's whole drawing is laid over what is behind it at its opacity: its text, and its own backgrounds
      const inside = bn && F.contains(bn), bg = inside ? mix(bc, behind, op) : bc;
      const plain = ratio(fg, bc), drawn = ratio(mix(fg, inside ? behind : bc, op), bg);
      out.n++; out.min = Math.min(out.min, drawn);
      if (drawn < (plain >= 7 ? 4.5 : 3)) out.bad.push({text: e.textContent.trim().slice(0, 30), plain, drawn});
    }
  }
  if (was === null) root.removeAttribute('data-theme'); else root.setAttribute('data-theme', was);
  if (bwas !== null) document.body.setAttribute('data-theme', bwas);
  return out;
};
// whether the content is drawn from the last launch: the element holding it, or one around it, says so
const marked = () => !!document.querySelector('[data-last-known]');

let ctx;
try {
  await py(['tests/app_device.py', 'words-pack', dev.tree + '/corpus/it-en.words.db', '8']);
  await py(['tests/app_device.py', 'latex-docs', dev.tree, '40']);
  check('paired with the computer', (await dev.pair()).body.ok);
  const before = Date.now() / 1000;
  await dev.devicePost('/settings/api/devices/sync-now', {});
  for (let t = Date.now(); Date.now() - t < 120000; await sleep(500)) {
    const st = (await dev.devicePost('/settings/api/devices/overview')).body.status;
    const ps = Object.values((st && st.partners) || {});
    if (ps.length && ps.every(p => p.state !== 'running' && (p.last_ok || 0) >= before)) break;
  }
  await dev.page.context().close();
  ctx = await dev.newContext('phone');

  /* ---------------- F: the first launch, nothing kept ---------------- */
  console.log('F the first launch: nothing kept, nothing invented');
  await Deno.remove(dev.tree + '/config/lastknown.json').catch(() => {});
  await hold();
  await dev.restartServer();
  {
    const page = await ctx.newPage();
    await page.goto(dev.base + '/', {waitUntil: 'domcontentloaded'});
    await sleep(1500);
    check('the hub with its counts held and nothing kept: no count drawn, nothing marked as last known',
          (await page.evaluate(PAGES[0].content)) === null && !(await page.evaluate(marked)));
    await release();
    await page.waitForFunction(PAGES[0].content, null, {timeout: 60000});
    await page.close();
  }

  /* ---------------- P: the pages with their answers ---------------- */
  console.log('P each page opened once with its answers');
  const fresh = {};
  for (const P of PAGES) {
    const page = await ctx.newPage();
    await page.goto(dev.base + P.path);
    await page.waitForFunction(P.content, null, {timeout: 60000});
    await page.waitForFunction(m => !document.querySelector('[data-last-known]'), null, {timeout: 60000});
    fresh[P.name] = await page.evaluate(P.content);
    console.log('   ' + P.name + ': ' + fresh[P.name].slice(0, 120));
    await page.close();
  }
  check('Parseh kept what the pages were told (config/lastknown.json)', await exists(dev.tree + '/config/lastknown.json'));

  /* ---------------- W: the second launch, the answers held ---------------- */
  console.log('W a second launch, the answers held');
  await hold();
  await dev.restartServer();
  const launched = dev.server.spawnedAt;
  const open = [];
  const shown = {};
  for (const P of PAGES) {
    // each page in a context of its own: every one holds a request open meanwhile, and one context's six connections
    // to the device would otherwise run out (what is drawn comes from the server, not from the WebView's storage)
    const page = await (await dev.newContext('phone')).newPage();
    const asked = Date.now();
    await page.goto(dev.base + P.path, {waitUntil: 'domcontentloaded', timeout: 60000});
    const got = await page.waitForFunction(P.content, null, {timeout: 8000}).then(() => true, () => false);
    shown[P.name] = Date.now();
    const said = got ? await page.evaluate(P.content) : null;
    check(P.name + ': its content is drawn while its answer is held (' + (shown[P.name] - asked) + ' ms after it was asked)',
          got, 'nothing after 8 s');
    if (got) {
      check(P.name + ': drawn as the last launch knew it, and marked so', await page.evaluate(marked));
      if (P.name === 'the hub' || P.name === 'the Words door')
        check(P.name + ': the same as the last answer: ' + said.slice(0, 80), said === fresh[P.name], fresh[P.name]);
      if (P.inert)
        check(P.name + ': not tappable while it is the last launch\'s', await page.evaluate(() =>
          [...document.querySelectorAll('[data-last-known]')].some(e => e.inert)));
      // what was drawn from the last launch (the hub's Settings door may say "syncing now": the server wrote it
      // into the page at this launch, which is today's answer)
      const text = await page.evaluate(() => [...document.querySelectorAll('[data-last-known]')].map(e => e.innerText).join('\n'));
      /* the faded drawing still READS (a0.8.0 UX lane U4, finding 18's rules): in light, dark and sepia, each text run
         under a [data-last-known] mark, composited as drawn (the mark's opacity over what is behind it), at least
         4.5 : 1 where the text unfaded is the page's ink (7 : 1 or more), at least 3 : 1 for the dim lines */
      for (const theme of ['light', 'dark', 'sepia']) {
        const low = await page.evaluate(fadedContrast, theme);
        check(`${P.name}: the faded drawing reads in ${theme} (${low.n} runs, lowest ${low.min} : 1)`,
              low.n > 0 && !low.bad.length, JSON.stringify(low.bad.slice(0, 4)));
      }
      check(P.name + ': never "syncing now", never a computer reachable or not, from the last launch',
            !/syncing now|cannot be reached|● reachable/.test(text), text.slice(0, 300));
    }
    open.push({P, page});
  }

  /* ---------------- R: the answers let go ---------------- */
  console.log('R the answers let go');
  const released = Date.now();
  await release();
  for (const {P, page} of open) {
    // the marks gone, nothing inert, and the content there, all at once (each asked of the page in turn)
    let live = false;
    for (let t = Date.now(); !live && Date.now() - t < 60000; live || await sleep(200))
      live = await page.evaluate(() => !document.querySelector('[data-last-known]') &&
                                       ![...document.querySelectorAll('[inert]')].some(e => e.matches('#wd-root, [data-me], [data-partners]')))
             && (await page.evaluate(P.content)) !== null;
    check(P.name + ': this launch\'s answer drawn in its place, live again', live);
  }
  for (const {P, page} of open) if (P.name !== 'the hub') await page.context().close();
  const hub = open.find(o => o.P.name === 'the hub').page;

  /* ---------------- L: the LaTeX drawings' cache last ---------------- */
  console.log('L the LaTeX drawings\' cache is the launch\'s last work, and it completes');
  let rows = [], latex;
  for (let t = Date.now(); Date.now() - t < 180000; await sleep(500)) {
    rows = (await timeline()).filter(r => r.t0 >= launched / 1000 - 1);
    latex = rows.find(r => r.what === LATEX);
    if (latex) break;
  }
  check('the LaTeX drawings\' cache was repaired in this launch', !!latex);
  if (latex) {
    const at = latex.t0 * 1000;
    console.log('   it ran from ' + Math.round(at - launched) + ' to ' + Math.round(latex.t1 * 1000 - launched) + ' ms after the launch');
    check('it began after every page had drawn its content', Object.values(shown).every(s => s <= at),
          JSON.stringify(Object.fromEntries(Object.entries(shown).map(([k, v]) => [k, Math.round(v - at)]))));
    check('it began after the pages had their answers (it waited for them)', at >= released,
          Math.round(at - released) + ' ms');
    const steps = rows.filter(r => /^start step: /.test(r.what));
    check('it began after the start\'s steps after the bind', steps.length > 0 && steps.every(r => r.t1 * 1000 <= at),
          JSON.stringify(steps.map(r => [r.what, Math.round(r.t1 * 1000 - at)])));
    const syncs = rows.filter(r => /^sync: an exchange/.test(r.what) && r.t0 * 1000 < at);
    check('and with no sync running: every exchange begun before it had ended (' + syncs.length + ')',
          syncs.every(r => r.t1 * 1000 <= at), JSON.stringify(syncs.map(r => [Math.round(r.t0 * 1000 - at), Math.round(r.t1 * 1000 - at)])));
    const owners = JSON.parse(await Deno.readTextFile(dev.tree + '/latex-drawn/owners.json').catch(() => '{}'));
    check('and it completed: the owners of the drawings repaired in this launch',
          (owners.repaired || 0) * 1000 >= launched && Array.isArray((owners.owners || {}).__repair__),
          JSON.stringify(owners).slice(0, 200));
  }
  // the hub's sync meter once the launch's syncs are over (they were, before the cache began): it goes, or it says
  // what moved -- never a line of zeros left at the top of the hub, which is what a launch with nothing new left
  const ZEROS = /0 received · (0 sent · )?0 waiting · 0 failed/;
  const meter = () => [...document.querySelectorAll('[data-sync-progress]')].filter(b => !b.hidden).map(b => b.innerText).join(' | ');
  await hub.waitForFunction(z => { const m = [...document.querySelectorAll('[data-sync-progress]')].filter(b => !b.hidden);
                                   return !m.length || m.every(b => !b.querySelector('progress:not([hidden])')) &&
                                          m.some(b => new RegExp(z).test(b.innerText)); },
                            ZEROS.source, {timeout: 20000}).catch(() => {});
  const said = await hub.evaluate(meter);
  check('the hub\'s sync meter, the syncs over: gone, or what moved -- never a line of zeros', !ZEROS.test(said), said);
  await hub.context().close();
} catch (e) {
  tally.failed++;
  console.log('  FAIL the suite stopped: ' + (e.stack || e));
} finally {
  await release();
  if (ctx) await ctx.close().catch(() => {});
  await dev.close();
  await Deno.remove(scratch, {recursive: true}).catch(() => {});
}
console.log('app_launch: ' + tally.passed + ' passed, ' + tally.failed + ' failed');
Deno.exit(tally.failed ? 1 : 0);
