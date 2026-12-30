// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK BEING KEPT ON A DEVICE: the browser's own background download, which goes on with no page open and its worker stopped, and across
   the computer killed; and the worker's own way, where the browser has no such download (the iPad, Firefox).  No stage has these.  What the
   sheet offers and each line says is the pages' tests'. */
import { chromium } from 'npm:playwright-core@1.52.0';
import { journey } from '../journey.mjs';
import { gearClose, gearOpen } from '../../lib/gear_driver.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const PHONE = {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true}, BIG = 'big.wav', BYTES = 200_000_000;
let HERE;                                      // the English book's reader, which has recordings
const install = {harness: 'tests/mobile_harness.py', args: ['serve', '{tree}', '{port}'], build: async tree => {
  const r = await new Deno.Command(PY, {args: ['tests/mobile_harness.py', 'build', tree], cwd: ROOT}).output(), text = b => new TextDecoder().decode(b);
  if (!r.success) throw Error(text(r.stderr).slice(-1500));
  HERE = JSON.parse(text(r.stdout).trim().split('\n').pop()).readers.en;
  const f = await Deno.open(`${tree}/root${HERE.replace(/reader\/$/, '')}audio/${BIG}`, {write: true, create: true});
  await f.truncate(BYTES); f.close();
}};
const nap = ms => new Promise(r => setTimeout(r, ms));

/* The device: its pages, and what is on it. */
function device(t, ctx) {
  const d = {audio: name => HERE.replace(/reader\/$/, 'audio/') + name};
  d.page = async path => {
    const p = t.page = await ctx.newPage(); p.touch = true; p.setDefaultTimeout(30000);
    if (path) await p.goto(t.base + path);
    return p;
  };
  d.book = async () => {
    const p = await d.page('/?mode=mobile');
    await t.until('the worker in charge', () => p.evaluate(() => !!navigator.serviceWorker.controller));
    await p.goto(t.base + HERE);
    await t.until('the book, and the worker in charge of it', () => p.evaluate(() => !!(window.ParsehKeep && navigator.serviceWorker.controller)));
    if (await p.locator('.pf-bar .pf-stay').count()) await p.tap('.pf-bar .pf-stay');
    return p;
  };
  // exactly these recordings ticked, and the press (`before` it: what happens on the computer meanwhile)
  d.keep = async (names, before) => {
    const p = t.page;
    await gearOpen(p, 'interface');
    await p.tap('.kp-keep:enabled');
    await t.until('the sheet has looked at what is here', () => p.evaluate(() => !!document.querySelector('.kp-sheet') && !/^Looking at/.test((document.querySelector('.kp-check') || {}).textContent || '')));
    for (const box of await p.locator('.kp-row input').all()) {
      const v = await box.getAttribute('value');
      if (v && v !== 'on' && /\/audio\//.test(v) && await box.isChecked() !== names.some(n => v.endsWith('/' + n))) await box.tap();
    }
    if (before) await before();
    await p.tap('.kp-sheet .kp-go');
    await t.until('the press taken', () => p.evaluate(() => !document.querySelector('.kp-sheet') || !!document.querySelector('.kp-room')));
    if (await p.locator('.kp-room').count()) await p.tap('.kp-sheet .kp-go');
  };
  d.kept = () => t.page.evaluate(id => JSON.parse(localStorage.getItem('parseh_kept') || '{}')[id] || null, HERE);
  d.has = (url, cache = 'parseh-kept-' + HERE) => t.page.evaluate(async ([c, url]) => { const r = await caches.has(c) && await (await caches.open(c)).match(url, {ignoreVary: true}); return r ? (await r.blob()).size : -1; }, [cache, url]);
  d.coming = () => t.page.evaluate(async () => {
    const r = await navigator.serviceWorker.getRegistration(), out = {};
    for (const id of await r.backgroundFetch.getIds()) { const g = await r.backgroundFetch.get(id); if (g) out[id.split(':')[2]] = g.downloaded; }
    return out;
  });
  // the gear's own list of what is on this device: these two recordings
  d.listed = async () => {
    await gearOpen(t.page, 'interface');
    await t.until('what is on this device drawn', () => t.page.evaluate(() => document.querySelectorAll('.kp-odrec').length > 0));
    return t.page.evaluate(names => Object.fromEntries([...document.querySelectorAll('.kp-odrec')].map(r => [r.dataset.url.split('/').pop(), r.querySelector('.kp-odsize').textContent.split(' · ').pop()]).filter(([n]) => names.includes(n))), ['part1.mp3', BIG]);
  };
  // the computer let go for moments, until some of the recording has come and not all; left silent.  Read only once the browser's count
  // stands still: on a busy computer it runs behind what has really come
  d.halfway = async open => {
    for (const end = Date.now() + 90000; Date.now() < end;) {
      t.srv.resume(); await nap(open); t.srv.pause();
      let had = -1, same = 0;
      while (same < 4) { const now = (await d.coming()).rec || 0; same = now === had ? same + 1 : 0; had = now; await nap(150); }
      if (had > 0 && had < BYTES) return had;
    }
    throw Error('the recording was never seen halfway: ' + JSON.stringify(await d.coming()));
  };
  return d;
}

journey('offline: a book kept with its page closed, and one stopped halfway', {install}, async t => {
  const ctx = await t.page.context().browser().newContext(PHONE), d = device(t, ctx), {srv} = t;
  let p = await d.book();
  await d.keep(['part1.mp3']);
  await t.until('both downloads with the browser', async () => Object.keys(await d.coming()).sort().join() === 'rec,text');
  srv.pause();
  await p.close();
  p = await d.page();
  const cdp = await ctx.newCDPSession(p);
  await cdp.send('ServiceWorker.enable'); await cdp.send('ServiceWorker.stopAllWorkers');
  srv.resume();
  await p.goto(t.base + '/manifest.webmanifest');
  await t.until('it all put away with no page of Parseh open', () => p.evaluate(async () => await caches.has('parseh-jobs') && (await (await caches.open('parseh-jobs')).keys()).some(k => /\/end$/.test(new URL(k.url).pathname))));
  t.eq([await d.has(HERE) > 0, await d.has(d.audio('part1.mp3')) > 0, await d.has('/lib/parseh.js', 'parseh-shared') > 0, await d.has('/lib/parseh.js')], [true, true, true, -1], "the book's files in its own cache, Parseh's in the shared one");
  await p.goto(t.base + '/');
  t.has(await p.locator('.kp-news .kp-newsline').textContent(), 'is on this phone now', 'the next page opened says so');
  t.ok((await d.kept()).media.includes(d.audio('part1.mp3')), 'and writes down what is kept');

  // a large recording as well, stopped from the list while it comes
  await p.close();
  p = await d.book();
  await d.keep(['part1.mp3', BIG]);
  t.ok(await d.halfway(12) > 0, 'halfway');
  await p.close();
  p = await d.page('/m/kept/');
  await t.until('the list says it is coming', () => p.evaluate(() => /^coming — \d+%$/.test((document.querySelector('.m-coming') || {}).textContent || '')));
  await p.tap('.m-keptstop');
  srv.resume();
  t.has(await p.locator('.m-keptnews').textContent(), 'stopped on this phone', 'Stop says so');
  t.eq([await d.has(HERE) > 0, await d.has(d.audio('part1.mp3')) > 0, await d.has(d.audio(BIG))], [true, true, -1], 'what was there stays; the recording that had not come is not there');
  p = await d.page(HERE);
  t.eq(await d.listed(), {'part1.mp3': 'here', [BIG]: 'on the computer'}, "the gear's list says so");
  await gearClose(p);
  const room = await ctx.newCDPSession(p), used = await p.evaluate(async () => (await navigator.storage.estimate()).usage);
  await room.send('Storage.overrideQuotaForOrigin', {origin: t.base, quotaSize: used + BYTES / 2});
  await d.keep(['part1.mp3', BIG]);
  await t.until('no room for it, said', () => p.evaluate(() => /no room on this phone for 1 of its files/.test((document.getElementById('parseh-toast') || {}).textContent || '')));
  t.eq(await d.listed(), {'part1.mp3': 'here', [BIG]: 'on the computer'}, 'and where there was no room for it');

  // the browser told to let nothing download in the background
  const who = (await room.send('Target.getTargetInfo')).targetInfo.browserContextId, all = await ctx.browser().newBrowserCDPSession();
  await all.send('Browser.setPermission', {permission: {name: 'background-fetch'}, setting: 'denied', origin: t.base, browserContextId: who});
  await gearClose(p);
  await d.keep(['part1.mp3', BIG]);
  await t.until('its refusal, said', () => p.evaluate(() => /^Chrome will not download for Parseh in the background/.test((document.getElementById('parseh-toast') || {}).textContent || '')));
  t.eq([await d.coming(), await d.has(d.audio('part1.mp3')) > 0], [{}, true], 'the browser refusing, nothing is fetched and nothing given back');
});

journey('offline: a book kept where the browser has no download of its own', {install}, async t => {
  const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true, args: ['--disable-blink-features=BackgroundFetch']});
  try {
    const d = device(t, await browser.newContext(PHONE)), p = await d.book(), {srv} = t;
    t.eq(await p.evaluate(async () => 'backgroundFetch' in await navigator.serviceWorker.getRegistration()), false, 'no download of the browser\'s own');
    await d.keep(['part1.mp3']);
    await t.until('kept', async () => !!await d.kept());
    t.eq([await d.has(HERE) > 0, await d.has('/lib/parseh.js', 'parseh-shared') > 0], [true, true], 'the worker brought it all');
    // a recording ticked that the computer no longer has when it is fetched
    const big = srv.tree + '/root' + d.audio(BIG);
    await d.keep(['part1.mp3', BIG], () => Deno.rename(big, big + '.away'));
    await t.until('the press over', () => p.evaluate(() => /could not be fetched/.test((document.getElementById('parseh-toast') || {}).textContent || '')));
    t.eq(await d.listed(), {'part1.mp3': 'here', [BIG]: 'on the computer'}, 'a recording gone from the computer is not listed as here');
    await srv.down();
    await p.goto(t.base + HERE);
    const range = await p.evaluate(async u => { const r = await fetch(u, {headers: {Range: 'bytes=100-199'}}); return [r.status, (await r.arrayBuffer()).byteLength]; }, d.audio('part1.mp3'));
    t.eq([await p.evaluate(() => document.querySelectorAll('.sub').length > 0), range], [true, [206, 100]], 'the computer off: the book opens, and its recording can be played from any place');
  } finally { await browser.close(); }
});

journey('offline: the computer killed while a recording comes', {install}, async t => {
  // a device's own profile: a private one never goes on with a download
  const ctx = await chromium.launchPersistentContext(t.srv.tree + '/profile', {executablePath: Deno.env.get('CHROME_BIN'), headless: true, ...PHONE});
  try {
    const d = device(t, ctx), {srv} = t;
    await d.book();
    await d.keep([BIG]);
    // (a computer's Chromium holds its first download back until a minute after its start)
    for (const end = Date.now() + 90000; !(await d.kept()) && !(await d.coming()).rec && Date.now() < end;) { srv.resume(); await nap(2); srv.pause(); await nap(300); }
    const had = await d.halfway(2);
    srv.resume();
    await srv.down({signal: 'SIGKILL'});
    t.eq([had > 0 && had < BYTES, await d.has(d.audio(BIG))], [true, -1], 'killed halfway');
    await srv.up();
    for (const end = Date.now() + 120000; !((await d.kept() || {}).media || []).includes(d.audio(BIG)) && Date.now() < end;) await nap(200);
    t.eq([await d.has(d.audio(BIG)), await d.has(HERE) > 0], [BYTES, true], 'started again: the download goes on by itself and arrives whole');
  } finally { await ctx.close(); }
});
