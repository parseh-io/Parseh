// SPDX-License-Identifier: GPL-3.0-or-later
/* A KEPT BOOK WHOSE DEVICE LACKS THE SCRIPTS OF THE "?" AND THE GUIDE LINK, THE COMPUTER SILENT: they are written into the head, so a copy the device has
   not got, asked of a computer that says nothing, held the page blank for half a minute (lib/sw.js EXTRAS).  Only a real worker and a server that stops show it. */
import { journey } from '../journey.mjs';
import { until } from '../../lib/check.mjs';

const PY = Deno.env.get('PARSEH_PYTHON') || 'python3', said = new TextDecoder(), TWO = ['/lib/explain.js', '/lib/guidelink.js'];
let reader = '';
const build = async tree => {
  const o = await new Deno.Command(PY, {args: ['tests/mobile_harness.py', 'build', tree], stdout: 'piped', stderr: 'piped'}).output();
  if (!o.success) throw Error(said.decode(o.stderr));
  reader = JSON.parse(said.decode(o.stdout).trim().split('\n').pop()).readers.fa;
};
journey('bars: a kept book without two of its scripts, the computer silent', {install: {harness: 'tests/mobile_harness.py', build, args: ['serve', '{tree}', '{port}'], ready: '/'}}, async t => {
  const ctx = await t.page.context().browser().newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true}), p = await ctx.newPage();
  t.page = p;
  await t.open('/m/books/');
  await p.evaluate(() => localStorage.setItem('parseh_mode', 'mobile'));
  await p.goto(t.base + reader);                 // (not t.open: the book's timings are not there, and a refusal the page never reads keeps it from being at rest)
  await p.evaluate(() => navigator.serviceWorker.ready.then(() => true));
  await p.reload();
  await t.until('the worker answers for the page', () => p.evaluate(() => !!navigator.serviceWorker.controller && !!document.querySelector('header .pg-gear')));
  const kept = await p.evaluate(async two => {
    const c = await caches.open('parseh-kept-suite'), of = performance.getEntriesByType('resource').map(e => new URL(e.name)).filter(u => u.origin === location.origin && /\.(js|css|otf|ttf|woff2?|json)$/.test(u.pathname)).map(u => u.pathname + u.search);
    for (const u of new Set([location.pathname, ...of])) await c.add(u).catch(() => {});
    for (const k of await caches.keys()) for (const u of two) await (await caches.open(k)).delete(u, {ignoreVary: true});
    return (await c.keys()).length;
  }, TWO);
  t.ok(kept > 20, 'the page and what it is made of are kept', kept);
  t.srv.pause();
  try {
    p.goto(t.srv.base + reader, {waitUntil: 'commit'}).catch(() => {});
    await until(() => p.evaluate(path => location.pathname === path && !document.querySelector('header .px-ask') && !!document.querySelector('.para')?.getClientRects().length, reader).catch(() => false), 'its text', {ms: 5000, every: 50});
    t.ok(true, 'the text is on the screen within five seconds, the two not there');
  } finally { t.srv.resume(); }
});
