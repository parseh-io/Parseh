// SPDX-License-Identifier: GPL-3.0-or-later
/* THE APP'S BOOKS SHELF LEFT OPEN WHILE SYNC TAKES A BOOK AWAY (a0.8.5; docs/sync.md "The delete box"), on the
   launcher's device PAIRED WITH A REAL COMPUTER (tests/applaunch.mjs), at a phone's width, by touch.

     * the device's seeded books reach the computer; the computer deletes one (its own door), the deletion reaches the
       device, and the device's /m/books/, left open, is shown again (the app resumed): the card is gone;
     * the computer deletes another; the device's card is still drawn (nothing shown again): Delete… on it answers
       that it was already gone -- never "Not deleted" -- and the card goes;
     * the shelf afterwards in every form of the app, light and dark (screenshots when a gallery is given).

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_shelf_after_sync.mjs [gallery dir] */
import { startDevice } from './applaunch.mjs';

let passed = 0;
const fails = [], notes = [];
const assert = (v, m) => { if (!v) { fails.push(m); console.log('  FAIL', m); return false; } passed++; console.log('  ok', m); return true; };
const note = m => { notes.push(m); console.log('  NOTE', m); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const GALLERY = Deno.args[0] || '';
if (GALLERY) await Deno.mkdir(GALLERY, {recursive: true});
async function until(fn, ms = 30000, every = 300) {
  const t = Date.now();
  for (;;) { let v; try { v = await fn(); } catch (e) { if (!/context was destroyed|navigation/i.test(String(e))) throw e; }
    if (v) return v; if (Date.now() - t > ms) return v; await sleep(every); }
}
const exists = p => { try { Deno.statSync(p); return true; } catch (_) { return false; } };

const dev = await startDevice({form: 'phone', tree: 'seeded', partner: true, limits: true, headless: true, keep: !!Deno.env.get('KEEP')});
const D = dev.run + '/device/root', P = dev.run + '/partner/root';
try {
  const paired = await dev.pair();
  assert(paired.status === 200, 'paired with the real computer');
  const st0 = (await dev.devicePost('/settings/api/devices/state')).body;
  const pid = st0.partners[0].id;
  async function syncNow() {
    const t0 = Date.now() / 1000;
    await dev.devicePost('/settings/api/devices/sync-now', {});
    return await until(async () => {
      const s = (await dev.devicePost('/settings/api/devices/overview')).body.status.partners[pid] || {};
      return s.sent && s.sent.at > t0 && s.state === 'idle' ? s : null;
    }, 180000, 700);
  }
  const books = ['english/mini-en', 'persian/mini-fa'];
  assert(await syncNow(), 'a sync ran');
  assert(await until(() => books.every(b => exists(P + '/books/' + b + '/book.json')), 120000, 1000),
         'the device\'s books are on the computer');
  const page = dev.page;
  const errors = [];
  page.on('pageerror', e => { errors.push(e.message); console.log('  pageerror:', e.message.slice(0, 300)); });
  const cdp = await page.context().newCDPSession(page);
  page.on('framenavigated', f => { if (f === page.mainFrame()) console.log('  (navigated', f.url(), new Date().toISOString().slice(11, 19) + ')'); });
  const card = b => page.evaluate(x => document.querySelectorAll(`.m-book[data-book="${x}"], a.m-book[href^="/books/${x}/"]`).length, b);
  async function tap(sel) { const l = page.locator(sel).filter({visible: true}).first(); await l.evaluate(e => e.scrollIntoView({block: 'center'})); await sleep(200); await l.tap(); await sleep(500); }
  async function hold(sel) {
    const r = await page.evaluate(s => { const e = document.querySelector(s); e.scrollIntoView({block: 'center'}); const b = e.getBoundingClientRect();
      return {x: b.x + b.width / 2, y: b.y + 20}; }, sel);
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [r]});
    await sleep(800);
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
    await sleep(500);
  }

  console.log('\n== the computer deletes a book; the device\'s shelf, left open, is shown again');
  await dev.open('/m/books/');
  assert(await until(async () => await card(books[0]) > 0 && await card(books[1]) > 0, 15000), 'the shelf shows both books');
  let r = await dev.partnerPost('/books/' + books[0] + '/__delete', {});
  assert(r.status === 200 && r.body.ok, 'the computer deletes ' + books[0]);
  await syncNow();
  assert(await until(() => !exists(D + '/books/' + books[0] + '/book.json'), 60000), 'the deletion reached the device (its book.json gone; the build sync does not carry stays)');
  assert(await card(books[0]) > 0, 'the open shelf still draws its card');
  await dev.background(); await sleep(300); await dev.resume();
  assert(await until(async () => await card(books[0]) === 0, 15000), 'shown again: the card is gone (the shelf drawn again)');
  assert(await card(books[1]) > 0, 'the other book is still there');

  console.log('\n== a card still drawn: Delete… on a book already deleted on the computer');
  r = await dev.partnerPost('/books/' + books[1] + '/__delete', {});
  assert(r.status === 200 && r.body.ok, 'the computer deletes ' + books[1]);
  await syncNow();
  assert(await until(() => !exists(D + '/books/' + books[1] + '/book.json'), 60000), 'the deletion reached the device');
  assert(await card(books[1]) > 0, 'its card is still drawn');
  await hold(`[data-ah-del="book:${books[1]}"]`);
  await tap('#ah-sel-delete');
  const ask = await until(() => page.evaluate(() => (document.querySelector('.dk-dialog.dk-in') || {}).textContent || ''), 10000);
  // a0.8.5: the bin is not where a book already deleted on the computer goes -- the sheet says what is true
  assert(/already deleted on/.test(ask) && !/bin/.test(ask), 'Delete… says it was already deleted there, no bin: ' + ask.slice(0, 200));
  if (GALLERY) await page.screenshot({path: `${GALLERY}/app-already-deleted--phone.png`});
  await tap('.dk-dialog.dk-in .dk-primary');
  await sleep(1500);
  const refused = await page.evaluate(() => [...document.querySelectorAll('.dk-sheet.dk-in')].map(s => s.textContent).join(' | '));
  assert(!/Not deleted|no book here/.test(refused), 'never "Not deleted" / "no book here": ' + refused.slice(0, 200));
  assert(await until(async () => await card(books[1]) === 0, 15000), 'the card goes');
  const said = await until(() => page.evaluate(() => (document.querySelector('.ah-toast') || {}).textContent || ''), 5000, 100);
  assert(/already deleted/.test(said) && !/bin for 30 days/.test(said), 'the shelf says it was already deleted: ' + said);
  if (GALLERY) {
    await dev.shots(GALLERY, 'app-books-after-light');
    await dev.shots(GALLERY, 'app-books-after-dark', async p => {
      await p.evaluate(() => { localStorage.setItem('parseh_theme', 'dark'); document.documentElement.setAttribute('data-theme', 'dark'); });
      await sleep(300);
    });
  }
  assert(!errors.length, 'no page error: ' + errors.join(' | ').slice(0, 300));
} catch (e) {
  fails.push('the suite stopped: ' + (e.stack || e));
  console.log(e);
} finally {
  await dev.close();
}
console.log(`\napp_shelf_after_sync: ${passed} passed, ${fails.length} failed`);
for (const n of notes) console.log('  NOTE', n);
if (fails.length) { console.log(fails.join('\n')); Deno.exit(1); }
