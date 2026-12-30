// SPDX-License-Identifier: GPL-3.0-or-later
/* PARSEH INSTALLED ON A DEVICE AS AN APP: the browser's own judgement of what can be installed, and the worker that brings the way in by
   itself, says how far it is, and leaves the studio's letters for the first note opened.  Then the computer off. */
import { chromium } from 'npm:playwright-core@1.52.0';
import { journey } from '../journey.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
let MADE;
const install = {harness: 'tests/mobile_harness.py', args: ['serve', '{tree}', '{port}'], ready: '/', build: async tree => {
  const r = await new Deno.Command(PY, {args: ['tests/mobile_harness.py', 'build', tree], cwd: ROOT}).output(), text = b => new TextDecoder().decode(b);
  if (!r.success) throw Error(text(r.stderr).slice(-1500));
  MADE = JSON.parse(text(r.stdout).trim().split('\n').pop());
}};

journey('offline: installed as an app, it gets itself ready', {install}, async t => {
  const get = async path => (await fetch(t.base + path)).json(), shell = await get('/__shell'), wayIn = shell.pages.length + shell.apis.length + shell.files.length;
  const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
  const ctx = await browser.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true}), p = t.page = await ctx.newPage(), cdp = await ctx.newCDPSession(p);
  p.setDefaultTimeout(60000);
  // every line the hub says while it gets ready, and what the worker says it has done
  await p.addInitScript(() => {
    window.lines = []; window.done = {};
    new MutationObserver(() => { const s = document.querySelector('[data-parseh-warm]'), said = s && (s.hidden ? '' : s.textContent); if (s && said !== lines.at(-1)) lines.push(said); })
      .observe(document, {subtree: true, childList: true, characterData: true, attributes: true});
    navigator.serviceWorker.addEventListener('message', e => { const w = e.data && e.data.warmed; if (w && w.what) done[w.what] = w; });
  });
  const kept = () => p.evaluate(async us => (await Promise.all(us.map(u => caches.match(u)))).filter(Boolean).length, shell.later);
  await p.goto(t.base + '/?mode=mobile#top');
  t.eq(await p.evaluate(() => [document.documentElement.dataset.mode, localStorage.getItem('parseh_mode'), location.pathname + location.search + location.hash]), ['mobile', 'mobile', '/#top'], 'the app\'s address: the mobile mode, and the address given back without it');
  await p.evaluate(() => navigator.serviceWorker.ready.then(() => 0));
  await p.reload();
  const man = await cdp.send('Page.getAppManifest');
  t.eq([await p.evaluate(() => !!navigator.serviceWorker.controller), new URL(man.url).pathname, man.errors], [true, '/manifest.webmanifest', []], 'the worker takes the pages over, and the browser reads the manifest without an error');
  await t.until('the way in here', () => p.evaluate(() => !!done['way-in']));
  await t.until('the line gone', () => p.evaluate(() => document.querySelector('[data-parseh-warm]').hidden));
  const [of, lines] = await p.evaluate(() => [done['way-in'].of, lines]), counted = lines.filter(l => /^Getting ready — \d+ of \d+$/.test(l));
  t.eq([of, counted.length > 0, counted.filter(l => !l.endsWith(' of ' + wayIn)), lines.at(-1)], [wayIn, true, [], ''], 'by itself it brings every address of the way in, counts them as they come, and says nothing once ready');
  const [was, now, below] = await p.evaluate(() => {
    const tops = () => [...document.querySelectorAll('.hub-mobile .m-door')].map(d => Math.round(d.getBoundingClientRect().top)), s = document.querySelector('[data-parseh-warm]'), was = tops();
    s.textContent = 'Getting ready — 3 of 46'; s.hidden = false;
    const r = [was, tops(), s.getBoundingClientRect().top - [...document.querySelectorAll('.hub-mobile .m-door')].at(-1).getBoundingClientRect().bottom]; s.hidden = true; return r; });
  t.ok(was.length > 2 && String(was) === String(now) && below >= 0, 'its line stands under the last door, and moves none', [was, now, below]);
  t.eq([shell.later.length > 0, await kept()], [true, 0], 'the studio\'s letters are not brought with it');
  for (const [where, url] of [['the hub', '/'], ['the shelf', '/m/books/'], ['a reader', MADE.readers.fa], ['the decks', '/exercises/']]) {
    await p.goto(t.base + url);
    const why = async () => (await cdp.send('Page.getInstallabilityErrors')).installabilityErrors.map(e => e.errorId);
    await t.until(where + ' judged', async () => String(await why()) === 'in-incognito');
    t.eq([await why(), await p.locator('link[rel=manifest]').count()], [['in-incognito'], 1], where + ': can be installed (but for this browser\'s private window), its manifest named once');
  }

  const book = MADE.readers.en.replace(/reader\/$/, ''), at = [...(await (await fetch(t.base + MADE.readers.en)).text()).matchAll(/class="gap[^"]*"[^>]*data-at="([^"]+)"/g)][2][1];
  const note = await (await fetch(t.base + book + 'notes/api/marks', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({side: 'before', kind: 'sub', at, target: 'en'})})).json();
  t.eq(note.ok, true, '(a note is written beside a book)');
  await p.goto(t.base + MADE.readers.en);
  if (await p.locator('.pf-bar .pf-stay').count()) await p.tap('.pf-bar .pf-stay');
  await p.locator('.gap .mark').first().tap();
  await t.until('the letters here', () => p.evaluate(() => !!done.studio));
  t.eq([await p.evaluate(() => done.studio.of), await kept()], [shell.later.length, shell.later.length], 'the first note opened brings them, every one');

  await p.goto(t.base + '/');
  await p.tap('.hub-mobile a.m-appdoor[href="/m/install/"]');
  await p.waitForURL(t.base + '/m/install/');
  await t.until('it says that it is ready', () => p.evaluate(() => { const s = document.querySelector('[data-parseh-warm]'); return s && !s.hidden && /^Ready:/.test(s.textContent); }));
  await t.until('the browser asked', async () => !/^Asking/.test(await p.textContent('#m-appnow')));
  t.has(await p.textContent('#m-appnow'), 'This phone trusts Parseh', 'the hub\'s door to installing it: the page says that this device trusts Parseh, and that all is ready');
  t.eq(await p.locator('a[href$="parseh-ca.crt"]:visible').count(), 0, 'with no certificate to take');
  await t.srv.down();
  const head = async path => { await p.goto(t.base + path); return [await p.evaluate(() => location.pathname), await p.textContent('h1')]; };
  t.eq(await head('/m/books/'), ['/m/books/', 'Books'], 'the computer off: the shelf opens from the device');
  t.eq((await head('/books/persian/mini-fa/reader/'))[1], 'Parseh cannot be reached', 'and a book never kept says so in Parseh\'s words');
  await browser.close();
});
