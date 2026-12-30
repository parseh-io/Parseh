// SPDX-License-Identifier: GPL-3.0-or-later
/* IS THE COMPUTER THERE?, WITH NOTHING STOOD IN FOR: the real worker and the real page asking each other while the computer is slow, stopped (silent)
   and switched off, and the browser's own refresh, the finger that pulls the page down among them.  Each rule and its times:
   page/offline-away.mjs and fn/offline-worker.mjs. */
import { chromium } from 'npm:playwright-core@1.52.0';
import { journey } from '../journey.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
let MADE, TREE;
const install = {harness: 'tests/mobile_harness.py', args: ['serve', '{tree}', '{port}'], ready: '/', build: async tree => {
  const r = await new Deno.Command(PY, {args: ['tests/mobile_harness.py', 'build', tree], cwd: ROOT}).output(), text = b => new TextDecoder().decode(b);
  if (!r.success) throw Error(text(r.stderr).slice(-1500));
  MADE = JSON.parse(text(r.stdout).trim().split('\n').pop()); TREE = tree;
}};
const HUB = '/?mode=mobile', GONE = 'Parseh cannot be reached';
const there = () => !!window.ParsehActivity && ParsehActivity.reach().state === 'there' && !document.documentElement.hasAttribute('data-parseh-away');
const away = () => document.documentElement.getAttribute('data-parseh-away') === 'confirmed';
const how = p => p.evaluate(() => { const n = performance.getEntriesByType('navigation')[0]; return [n.type, n.deliveryType]; });

/* A phone, the worker in charge and the way in kept: the pages open from the phone when the computer is gone. */
async function phone(t, args = []) {
  const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true, args});
  // (not isMobile where the page is pulled: the emulated phone has no pull)
  const ctx = await browser.newContext({viewport: {width: 390, height: 844}, hasTouch: true, isMobile: !args.length}), p = t.page = await ctx.newPage();
  p.setDefaultTimeout(60000);
  await p.goto(t.base + HUB);
  await t.until('the worker in charge', () => p.evaluate(() => navigator.serviceWorker.ready.then(() => !!navigator.serviceWorker.controller)));
  await p.evaluate(() => new Promise(go => { const sw = navigator.serviceWorker; sw.addEventListener('message', e => e.data?.warmed?.what === 'way-in' && go()); sw.controller.postMessage({warm: 'way-in'}); }));
  await t.until('the computer there', () => p.evaluate(there));
  return {p, ctx, browser, home: async () => { await p.goto(t.base + HUB); await t.until('the computer there', () => p.evaluate(there)); }};
}

journey('offline: a page nobody kept, while the computer is slow, silent and off', {install}, async t => {
  const {p, ctx, browser, home} = await phone(t);
  const doc = async title => (await t.post('/studio/api/docs', {markdown: `---\ntitle: ${title}\nlang: en\ntarget: it\n---\n\nA page nobody kept.\n`})).meta.id;
  const slow = s => s ? Deno.writeTextFile(TREE + '/page-delay', String(s)) : Deno.remove(TREE + '/page-delay');
  const asked = async id => (await Deno.readTextFile(TREE + '/page-asked').catch(() => '')).split('\n').filter(l => l.startsWith(id + ' ')).length;
  /* the link followed from the page: [the title it came to, whether the worker answered, the pages it went through] */
  const follow = async (id, q = p) => {
    const went = []; let worker = null;
    const moved = f => f === q.mainFrame() && went.push(f.url()), answered = r => { if (r.request().isNavigationRequest() && r.frame() === q.mainFrame()) worker ??= r.fromServiceWorker(); };
    q.on('framenavigated', moved); q.on('response', answered);
    const arrived = q.waitForEvent('framenavigated', {timeout: 90000});
    await q.evaluate(u => { location.href = u; }, t.base + '/studio/doc/' + id);
    await arrived; await q.waitForLoadState('domcontentloaded');
    q.off('framenavigated', moved); q.off('response', answered);
    return [await q.evaluate(g => (document.querySelector('h1') || {}).textContent === g ? g : document.title.split(' ')[0], GONE), worker, went.length];
  };
  const [one, two, three, four] = [await doc('Slow'), await doc('Silent'), await doc('Off'), await doc('Tab')];
  await slow(6);
  t.eq([await follow(one), await asked(one)], [['Slow', true, 1], 1], 'six seconds slow: the page opens, answered by the worker, with no offline page on the way, and was made once');
  const tab = await ctx.newPage();
  await home();
  await tab.goto('about:blank');
  await tab.goto(t.base + '/studio/doc/' + four, {waitUntil: 'domcontentloaded', timeout: 90000});
  t.ok((await tab.title()).startsWith('Tab'), 'and typed in a tab of its own, another tab of Parseh answers for it', await tab.title());
  await tab.close(); await slow(0);
  await home();
  t.srv.pause();
  t.eq(await follow(two), [GONE, true, 1], 'the computer silent: the page that says it cannot be reached');
  t.srv.resume();
  await home();
  await t.srv.down();
  t.eq(await follow(three), [GONE, true, 1], 'the computer off: the same');
  await t.srv.up();
  await home();
  // a document's page is made when it is asked for: the browser waits for it itself, and the page stays
  await Deno.writeTextFile(TREE + '/export-delay', '4');
  let worker = null;
  p.on('response', r => { if (/\/download\//.test(r.url())) worker = r.fromServiceWorker(); });
  const [file] = await Promise.all([p.waitForEvent('download'), p.evaluate(u => { location.href = u; }, '/studio/download/' + one + '/html')]);
  t.eq([/\.html$/.test(file.suggestedFilename()), worker, await p.evaluate(() => location.pathname)], [true, false, '/'], 'a page made on demand, slower than the short deadline, comes as a file, and the page the person was on stays');
  await browser.close();
});

journey('offline: the page refreshed, and pulled down', {install}, async t => {
  const {p, browser} = await phone(t, ['--pull-to-refresh=1']), touch = await p.context().newCDPSession(p);
  await touch.send('Emulation.setTouchEmulationEnabled', {enabled: true, maxTouchPoints: 1});
  const offline = () => t.until('offline', () => p.evaluate(away)), online = () => t.until('online', () => p.evaluate(there));
  for (const path of [HUB, '/m/kept/']) {
    await p.goto(t.base + path);
    await online(); await t.srv.down(); await offline();
    await p.reload();
    await offline();
    t.eq((await how(p))[0], 'reload', `${path}: refreshed with the computer still off, it is offline again`);
    await t.srv.up();
    await p.reload();
    await online();
    const [type, from] = await how(p);
    t.eq([type, path === HUB || from], ['reload', path === HUB || 'cache-storage'], `${path}: refreshed with the computer on, it is online` + (path === HUB ? '' : ', though the worker answered it from the device'));
  }
  /* the finger: raw touches down the page.  A page that was refreshed has lost the mark put on it */
  const pull = async () => {
    const h = p.viewportSize().height, touchAt = (type, y) => touch.send('Input.dispatchTouchEvent', {type, touchPoints: y ? [{x: 195, y}] : []});
    await p.evaluate(() => { window.before = 1; scrollTo(0, 0); });
    await t.until('the top of the page', () => p.evaluate(() => scrollY === 0));
    await touchAt('touchStart', Math.min(200, h / 4));
    for (let y = Math.min(200, h / 4) + 15; y <= h - 60; y += 15) { await touchAt('touchMove', y); await p.evaluate(() => new Promise(requestAnimationFrame)); }
    await touchAt('touchEnd');
    await t.until('the page opened afresh', () => p.evaluate(() => window.before === undefined && document.readyState !== 'loading').catch(() => false));
    return (await how(p))[0];
  };
  const en = MADE.decks.en;
  for (const [name, path] of [['the hub', HUB], ['the book shelf', '/m/books/'], ['the videos', '/m/videos/'], ['what is kept', '/m/kept/'], ['the exercises', '/exercises/'], ['a deck', `/exercises/deck/${en.folder}/${en.slug}/`], ['a reader', MADE.readers.en], ['a video', `/youtube/v/${MADE.video}/`]]) {
    await p.goto(t.base + path);
    await online();
    if (await p.locator('.pf-bar .pf-stay').count()) await p.tap('.pf-bar .pf-stay');
    t.eq(await pull(), 'reload', `${name}: a pull at the top refreshes it`);
  }
  await p.goto(t.base + HUB);
  await online(); await t.srv.down(); await offline(); await t.srv.up();
  await pull(); await online();
  t.ok(true, 'pulled down while offline, with the computer back: online');
  await browser.close();
});
