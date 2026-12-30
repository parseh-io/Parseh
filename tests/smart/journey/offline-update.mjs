// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK AND A VIDEO KEPT ON A DEVICE, AND PARSEH UPDATED ON THE COMPUTER: the browser's own service worker, its caches and its change of worker, which
   no stage has.  The changed script comes four seconds late, so that the new worker is there before it: the old one must not be ended with
   the copy unwritten.  Then the computer silent, then off: the kept book opens from the device.  What the sheet and the lines say in every
   form are the pages' tests; what a worker decides, the functions'. */
import { journey } from '../journey.mjs';
import { gearOpen } from '../../lib/gear_driver.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), PJS = '/lib/parseh.js', PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
let VID;
const build = async tree => {
  const r = await new Deno.Command(PY, {args: ['tests/mobile_harness.py', 'build', tree], cwd: ROOT}).output();
  if (!r.success) throw Error(new TextDecoder().decode(r.stderr).slice(-1500));
  VID = JSON.parse(new TextDecoder().decode(r.stdout).trim().split('\n').pop()).video;
};

journey('offline: a kept book when Parseh is updated, silent and off', {install: {harness: 'tests/mobile_harness.py', args: ['serve', '{tree}', '{port}'], build}}, async t => {
  const {srv} = t, VIDEO = `/youtube/v/${VID}/`, BOOK = '/books/hindi/mini-hi/reader/', lib = srv.tree + '/root/lib';
  const phone = await t.page.context().browser().newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true});
  // every line said, as it appears: a toast is gone in seconds
  await phone.addInitScript(() => new MutationObserver(() => {
    const said = JSON.parse(localStorage.getItem('__said') || '[]');
    for (const e of document.querySelectorAll('#parseh-toast.show, .kp-updated')) if (/^Parseh (was updated|went back)/.test(e.textContent) && !e.__said) { e.__said = 1; said.push(e.textContent); }
    localStorage.setItem('__said', JSON.stringify(said));
  }).observe(document, {subtree: true, childList: true, characterData: true, attributes: true}));
  let loads = 0;
  const page = async () => { const p = t.page = await phone.newPage(); p.touch = true; p.setDefaultTimeout(30000); p.on('domcontentloaded', () => loads++); return p; };
  const caches_ = () => t.page.evaluate(async () => { const o = {}; for (const k of await caches.keys()) if (/^parseh-(kept|shared)/.test(k)) o[k] = (await (await caches.open(k)).keys()).length; return o; });
  const copy = url => t.page.evaluate(async url => {
    const r = await (await caches.open('parseh-shared')).match(url, {ignoreVary: true}); if (!r) return null;
    const b = await r.clone().arrayBuffer(), sum = [...new Uint8Array(await crypto.subtle.digest('SHA-256', b))].map(x => x.toString(16).padStart(2, '0')).join('');
    return {whole: sum === r.headers.get('x-parseh-kept-digest'), end: (await r.text()).trim().split('\n').at(-1)};
  }, url);
  const text = () => t.page.evaluate(() => document.querySelectorAll('.sub, #segs .seg').length);

  let p = await page();
  await p.goto(t.base + '/?mode=mobile');
  await t.until('the worker in charge', () => p.evaluate(() => !!navigator.serviceWorker.controller));
  await p.goto(t.base + BOOK);
  await t.until('the book, and the worker in charge of it', () => p.evaluate(() => !!(window.ParsehKeep && navigator.serviceWorker.controller)));
  if (await p.locator('.pf-bar .pf-stay').count()) await p.tap('.pf-bar .pf-stay');
  for (const [what, id] of [['book', BOOK], ['video', VIDEO]]) {
    if (id === VIDEO) await p.goto(t.base + id);
    await gearOpen(p, 'interface');
    await p.tap('.kp-keep:enabled');
    await p.tap('.kp-sheet .kp-go');
    await t.until(`the ${what} kept`, () => p.evaluate(id => !!JSON.parse(localStorage.getItem('parseh_kept') || '{}')[id], id));
  }
  const before = await caches_(), first = await copy(PJS), was = await p.evaluate(() => localStorage.getItem('parseh_release'));
  t.eq([before['parseh-kept-' + BOOK] > 0, before['parseh-kept-' + VIDEO] > 0, first.whole], [true, true, true], 'the book and the video are each in a cache of its own, each file with the digest the computer gave');
  t.eq(await p.evaluate(() => localStorage.getItem('__said')), '[]', 'a first install is no update: nothing is said');
  await p.close();

  // the computer updated in the meantime: another version, and one shared script changed
  await srv.down();
  const real = await Deno.realPath(lib), next = was.split('+')[0].replace(/\d+$/, n => String(+n + 1)), mark = '// changed by ' + next;
  await Deno.remove(lib); await Deno.mkdir(lib);
  for await (const e of Deno.readDir(real)) if (e.name !== 'parseh.js') await Deno.symlink(`${real}/${e.name}`, `${lib}/${e.name}`);
  await Deno.writeTextFile(lib + '/parseh.js', await Deno.readTextFile(real + '/parseh.js') + '\n' + mark + '\n');
  await srv.up({env: {PARSEH_TEST_VERSION: next}});
  await Deno.writeTextFile(srv.tree + '/script-delay', '4');
  p = await page(); loads = 0;
  await p.goto(t.base + BOOK);
  // (Chromium itself may hold a worker's update back for a minute after the last one)
  const end = Date.now() + 120000, said = () => p.evaluate(() => JSON.parse(localStorage.getItem('__said')));
  while (!(await said()).length && Date.now() < end) await new Promise(r => setTimeout(r, 100));
  t.eq([await said(), loads], [['Parseh was updated to ' + next], 1], 'the new worker is taken, one line says so, and the page is not loaded again under the hand');
  const boss = await p.evaluate(() => new Promise(ok => { navigator.serviceWorker.addEventListener('message', e => { if (e.data && e.data.release) ok(e.data.release); }); navigator.serviceWorker.controller.postMessage({release: 1}); }));
  t.eq([boss.version, boss.replaced, boss.previous], [next, true, was.split('+')[0]], 'the worker in charge is the new one, and knows which it replaced');
  await t.until('the changed script in the copy kept', async () => (await copy(PJS)).end === mark);
  const after = await caches_();
  t.eq([(await copy(PJS)).whole, after['parseh-kept-' + BOOK], after['parseh-kept-' + VIDEO], after['parseh-shared'] >= before['parseh-shared']], [true, before['parseh-kept-' + BOOK], before['parseh-kept-' + VIDEO], true], 'with its new digest; the book and the video are still kept, every file of them');
  await Deno.remove(srv.tree + '/script-delay');

  // the computer silent: it takes the call and answers nothing
  srv.pause();
  for (const [what, id] of [['book', BOOK], ['video', VIDEO]]) {
    const t0 = Date.now();
    await p.goto(t.base + id);
    t.eq([await text() > 0, Date.now() - t0 < 15000], [true, true], `the computer silent, the kept ${what} opens whole from the device, not after the worker's whole patience: ` + (Date.now() - t0) + ' ms');
  }
  srv.resume();
  await srv.down();
  await p.goto(t.base + BOOK);
  const off = await text() > 0;
  await p.goto(t.base + VIDEO);
  t.eq([off, await text() > 0, (await said()).length], [true, true, 1], 'the computer off, too, both; and the update is said once');
});
