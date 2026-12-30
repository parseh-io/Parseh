// SPDX-License-Identifier: GPL-3.0-or-later
/* A DECK OF EXERCISES ON A DEVICE, WITH THE COMPUTER SILENT AND OFF (§19.9, §19.10): one taken out is studied there, and its answers go home by
   themselves; one only kept crams there, and says at once that studying it needs the computer.  The browser's own worker and its caches,
   which no stage has. */
import { chromium } from 'npm:playwright-core@1.52.0';
import { journey } from '../journey.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
let MADE;
const install = {harness: 'tests/mobile_harness.py', args: ['serve', '{tree}', '{port}'], ready: '/', build: async tree => {
  const r = await new Deno.Command(PY, {args: ['tests/mobile_harness.py', 'build', tree], cwd: ROOT}).output(), text = b => new TextDecoder().decode(b);
  if (!r.success) throw Error(text(r.stderr).slice(-1500));
  MADE = JSON.parse(text(r.stdout).trim().split('\n').pop());
}};
const SOON = 15000;             // the worker's whole patience is longer

journey('offline: a deck taken out and a deck kept, the computer silent and off', {install}, async t => {
  const at = d => [`/exercises/deck/${d.folder}/${d.slug}/`, `/exercises/api/decks/${d.folder}/${d.slug}`], [PAGE, API] = at(MADE.decks.en), [KEPT, KAPI] = at(MADE.decks.fa);
  const ask = async (method, path, body) => { const r = await fetch(t.base + path, {method, headers: {'Content-Type': 'application/json'}, body: body && JSON.stringify(body)}); return {status: r.status, ...await r.json()}; };
  const deck = () => ask('GET', API), studied = async () => (await deck()).items.filter(i => ((i.schedule || {}).state || 'new') !== 'new').length;
  const all = (await deck()).items.map(i => i.id), theirs = (await ask('GET', KAPI)).items.map(i => i.id);
  await ask('POST', API + '/items/bulk', {action: 'set-new', ids: all});
  const parts = await ask('GET', API + '/__offline'), kparts = await ask('GET', KAPI + '/__offline');
  t.eq([parts.kind, parts.small.some(x => /static\/decks\.js$/.test(x.url)), kparts.small.some(x => x.url === KAPI + '/cram'), (kparts.media || []).length], ['deck', true, true, 0],
    'the computer says what a deck is made of: its scripts, and its exercises at an address that can be kept; nothing is left to pick');

  const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
  const ctx = await browser.newContext({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true, userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36'});
  await ctx.addInitScript(() => { const m = window.BackgroundFetchManager && BackgroundFetchManager.prototype, was = m && m.fetch; if (m) m.fetch = function () { localStorage.setItem('__bg', '1'); return was.apply(this, arguments); }; });
  const p = t.page = await ctx.newPage();
  p.setDefaultTimeout(60000);
  const text = sel => p.evaluate(s => ((document.querySelector(s) || {}).textContent || '').replace(/\s+/g, ' ').trim(), sel), shown = sel => p.locator(sel).isVisible();
  const kept = path => p.evaluate(k => !!JSON.parse(localStorage.getItem('parseh_kept') || '{}')[k], path);
  const waiting = () => p.evaluate(() => { const k = Object.keys(localStorage).find(x => x.startsWith('parseh_deck_answers:')); return k ? JSON.parse(localStorage.getItem(k)).length : 0; });
  const pick = ids => p.evaluate(([k, ids]) => sessionStorage.setItem(k, JSON.stringify(ids)), [`parseh-cram:${MADE.decks.fa.folder}/${MADE.decks.fa.slug}`, ids]);
  await p.goto(t.base + '/?mode=mobile');
  await t.until('the worker in charge', () => p.evaluate(() => navigator.serviceWorker.ready.then(() => !!navigator.serviceWorker.controller)));

  await p.goto(t.base + PAGE);
  await p.tap('#btn-takeout');
  await p.waitForSelector('#btn-giveback:not([hidden])');
  const out = (await deck()).checkout;
  t.eq([out.out, /Android phone/.test(out.device), await kept(PAGE)], [true, true, true], 'taken out: the computer knows which device has it, and the same press kept it there');
  await p.goto(t.base + KEPT);
  await p.waitForSelector('.kp-keep');
  t.eq(await text('.kp-keep'), 'Keep on this phone', '(the other is not kept yet)');
  await p.tap('.kp-keep');
  await p.click('.kp-sheet .kp-go');
  await t.until('the other kept', () => kept(KEPT));
  await t.until('its button', async () => await text('.kp-keep') === 'Change what is kept');
  t.eq([await shown('#btn-takeout'), await p.evaluate(() => localStorage.getItem('__bg'))], [true, null], 'the other is kept, and can still be taken out; neither came by the browser\'s own download');

  t.srv.pause();
  await pick(theirs.slice(0, 2));
  let t0 = Date.now();
  await p.goto(t.base + KEPT + 'cram');
  await t.until('an exercise', async () => await text('#cram-stage') && !/Loading/.test(await text('#cram-stage')));
  t.eq([Date.now() - t0 < SOON, await shown('#cram-cannot')], [true, false], 'the computer silent: the kept deck crams, and does not wait it out (' + (Date.now() - t0) + ' ms)');
  t.srv.resume();

  const study = await ask('POST', API + '/review', {item: all[0], rating: 'good'}), add = await ask('POST', API + '/items', {markdown: ':::exercise flashcard\ncard-type: vocab\ntarget: [x]{tl}\nmeaning: y\n:::'}), cram = await ask('POST', API + '/cram', {ids: all.slice(0, 2)});
  t.eq([study.status, study.conflict, add.status, cram.status, cram.cards.length > 0], [409, 'checked-out', 409, 200, true], 'while it is out the computer refuses to study it and to add to it; it still crams it');

  await p.goto(t.base + PAGE);
  await p.waitForSelector('#btn-giveback:not([hidden])');
  await t.srv.down();
  await p.goto(t.base + PAGE + 'study');
  for (let k = 0; k < 2; k++) {
    await p.waitForSelector('#btn-show:not([hidden]), #btn-check:not([hidden])');
    t.ok(await text('#study-stage'), 'the computer off: exercise ' + (k + 1) + ' of the deck taken out is there to study');
    await p.tap('#btn-show:not([hidden]), #btn-check:not([hidden])');
    await p.waitForSelector('#rating-bar:not([hidden])');
    await p.tap('#rating-bar [data-rating=good]');
    await t.until('the answer taken', async () => await waiting() === k + 1);
  }
  await pick(theirs);
  await p.goto(t.base + KEPT + 'cram');
  await t.until('the first of two', async () => await text('#cram-progress') === '1 of 2');
  const first = await text('#cram-stage');
  await p.tap('#cram-show');
  await p.tap('#cram-correct');
  await t.until('the second', async () => /^2 of 2/.test(await text('#cram-progress')));
  const second = await text('#cram-stage');
  t.ok(first && second && first !== second && !/Loading/.test(first + second) && !await shown('#cram-cannot'), 'and the kept one crams, one exercise after another', [first, second]);

  t0 = Date.now();
  await p.goto(t.base + KEPT + 'study');
  await p.waitForSelector('#study-cannot:not([hidden])');
  const took = Date.now() - t0, said = await text('#study-cannot');
  t.ok(took < SOON && /Studying needs the computer/.test(said) && /not out/.test(said) && /Cram this deck/.test(said), 'to study it is refused at once, with why, and with Cram this deck', [took, said]);
  await p.tap('#study-cannot a.btn');
  await p.waitForURL(/\/cram\b/);
  await t.until('it crams', async () => /of 2/.test(await text('#cram-progress')));
  t.lacks(await p.title(), 'cannot be reached', 'which, pressed, crams it');

  await t.srv.up();
  await p.goto(t.base + PAGE);
  await t.until('the answers gone home', async () => await studied() === 2);
  await t.until('none left here', async () => await waiting() === 0);
  t.ok(true, 'the computer back: the two answers are in its schedule, and the device holds none of them');
  await p.tap('#btn-giveback');
  await p.waitForSelector('#btn-takeout:not([hidden])');
  t.eq([(await deck()).checkout.out, await kept(PAGE), (await ask('POST', API + '/review', {item: all[0], rating: 'good'})).status], [false, true, 200], 'given back: its copy stays, and the computer studies it again');

  await ask('POST', API + '/checkout', {device: 'A lost phone', id: 'dev-lost'});
  await ask('POST', API + '/takeback', {});
  const late = await ask('POST', API + '/answers', {id: 'dev-lost', answers: [{item: all[0], rating: 'easy', at: new Date().toISOString()}]}), listed = (await deck()).checkout.refused;
  t.eq([late.applied, late.refused.length, late.taken_back, listed.length, /taken back/.test(listed[0].why)], [0, 1, true, 1, true], 'taken back from a device that does not come home: its late answers are refused, and the deck lists them with why');
  await browser.close();
});
