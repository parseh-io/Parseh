// SPDX-License-Identifier: GPL-3.0-or-later
/* THE APP'S BOOKS SHELF LEFT OPEN WHILE SYNC TAKES A BOOK AWAY (a0.8.5; docs/sync.md "The delete box"), on the
   launcher's device PAIRED WITH A REAL COMPUTER (tests/lib/applaunch.mjs), at a phone's width, by touch.

     * the device's seeded books reach the computer; the computer deletes one (its own door), the deletion reaches the
       device, and the device's /m/books/, left open, is shown again (the app resumed): the card is gone;
     * the computer deletes another; the device's card is still drawn (nothing shown again): Delete… on it answers
       that it was already gone -- never "Not deleted" -- and the card goes;
     * the shelf afterwards in every form of the app, light and dark (screenshots when a gallery is given).

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_shelf_after_sync.mjs [gallery dir] */
import { startDevice } from './lib/applaunch.mjs';
import { check, failed, until, sleep, done } from './lib/check.mjs';

const GALLERY = Deno.args[0] || '';
if (GALLERY) await Deno.mkdir(GALLERY, {recursive: true});
const exists = p => { try { Deno.statSync(p); return true; } catch (_) { return false; } };

const dev = await startDevice({form: 'phone', tree: 'seeded', partner: true, limits: true, headless: true, keep: !!Deno.env.get('KEEP')});
const D = dev.run + '/device/root', P = dev.run + '/partner/root';
try {
  const paired = await dev.pair();
  check(paired.status === 200, 'paired with the real computer');
  const st0 = (await dev.devicePost('/settings/api/devices/state')).body;
  const pid = st0.partners[0].id;
  async function syncNow() {
    const t0 = Date.now() / 1000;
    await dev.devicePost('/settings/api/devices/sync-now', {});
    return await until(async () => {
      const s = (await dev.devicePost('/settings/api/devices/overview')).body.status.partners[pid] || {};
      return s.sent && s.sent.at > t0 && s.state === 'idle' ? s : null;
    }, 'the sync over (sent after it began, idle)', {ms: 180000, every: 700});
  }
  const books = ['english/mini-en', 'persian/mini-fa'];
  check(await syncNow(), 'a sync ran');
  check(await until(() => books.every(b => exists(P + '/books/' + b + '/book.json')), 'the device\'s books on the computer', {ms: 120000, every: 1000}),
         'the device\'s books are on the computer');
  const page = dev.page;
  const errors = [];
  page.on('pageerror', e => { errors.push(e.message); console.log('  pageerror:', e.message.slice(0, 300)); });
  const cdp = await page.context().newCDPSession(page);
  page.on('framenavigated', f => { if (f === page.mainFrame()) console.log('  (navigated', f.url(), new Date().toISOString().slice(11, 19) + ')'); });
  const card = b => page.evaluate(x => document.querySelectorAll(`.m-book[data-book="${x}"], a.m-book[href^="/books/${x}/"]`).length, b);
  // a shelf shown again is a new page: one still loading has no card at all, neither the deleted one nor the others
  const loaded = () => page.evaluate(() => document.readyState === 'complete');
  async function tap(sel) { const l = page.locator(sel).filter({visible: true}).first(); await l.evaluate(e => e.scrollIntoView({block: 'center'})); await sleep(200); await l.tap(); }
  async function hold(sel) {
    const r = await page.evaluate(s => { const e = document.querySelector(s); e.scrollIntoView({block: 'center'}); const b = e.getBoundingClientRect();
      return {x: b.x + b.width / 2, y: b.y + 20}; }, sel);
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [r]});
    await sleep(800);   // a long press: the finger held 800 ms, past the shelf's hold to select
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
  }

  console.log('\n== the computer deletes a book; the device\'s shelf, left open, is shown again');
  await dev.open('/m/books/');
  check(await until(async () => await card(books[0]) > 0 && await card(books[1]) > 0, 'both books on the shelf', {ms: 15000}), 'the shelf shows both books');
  let r = await dev.partnerPost('/books/' + books[0] + '/__delete', {});
  check(r.status === 200 && r.body.ok, 'the computer deletes ' + books[0]);
  await syncNow();
  check(await until(() => !exists(D + '/books/' + books[0] + '/book.json'), 'the book.json gone on the device', {ms: 60000}), 'the deletion reached the device (its book.json gone; the build sync does not carry stays)');
  check(await card(books[0]) > 0, 'the open shelf still draws its card');
  await dev.background(); await sleep(300); await dev.resume();
  check(await until(async () => await loaded() && await card(books[0]) === 0, 'the card gone once shown again', {ms: 15000}), 'shown again: the card is gone (the shelf drawn again)');
  check(await card(books[1]) > 0, 'the other book is still there');

  console.log('\n== a card still drawn: Delete… on a book already deleted on the computer');
  r = await dev.partnerPost('/books/' + books[1] + '/__delete', {});
  check(r.status === 200 && r.body.ok, 'the computer deletes ' + books[1]);
  await syncNow();
  check(await until(() => !exists(D + '/books/' + books[1] + '/book.json'), 'the book.json gone on the device', {ms: 60000}), 'the deletion reached the device');
  check(await card(books[1]) > 0, 'its card is still drawn');
  await hold(`[data-ah-del="book:${books[1]}"]`);
  await tap('#ah-sel-delete');
  const ask = await until(() => page.evaluate(() => (document.querySelector('.dk-dialog.dk-in') || {}).textContent || ''), 'the Delete dialog\'s words', {ms: 10000});
  // a0.8.5: the bin is not where a book already deleted on the computer goes -- the sheet says what is true
  check(/already deleted on/.test(ask) && !/bin/.test(ask), 'Delete… says it was already deleted there, no bin: ' + ask.slice(0, 200));
  if (GALLERY) await page.screenshot({path: `${GALLERY}/app-already-deleted--phone.png`});
  await tap('.dk-dialog.dk-in .dk-primary');
  await sleep(1500);   // the delete's answer is in by 1.5 s: no sheet among those then open may say "Not deleted"
  const refused = await page.evaluate(() => [...document.querySelectorAll('.dk-sheet.dk-in')].map(s => s.textContent).join(' | '));
  check(!/Not deleted|no book here/.test(refused), 'never "Not deleted" / "no book here": ' + refused.slice(0, 200));
  check(await until(async () => await card(books[1]) === 0, 'the card gone', {ms: 15000}), 'the card goes');
  const said = await until(() => page.evaluate(() => (document.querySelector('.ah-toast') || {}).textContent || ''), 'the shelf\'s toast', {ms: 5000, every: 100});
  check(/already deleted/.test(said) && !/bin for 30 days/.test(said), 'the shelf says it was already deleted: ' + said);
  if (GALLERY) {
    await dev.shots(GALLERY, 'app-books-after-light');
    await dev.shots(GALLERY, 'app-books-after-dark', async p => {
      await p.evaluate(() => { localStorage.setItem('parseh_theme', 'dark'); document.documentElement.setAttribute('data-theme', 'dark'); });
      await sleep(300);
    });
  }

  console.log('\n== the videos\' and the decks\' shelves, left open while the computer deletes, shown again');
  const ls = p => { try { return [...Deno.readDirSync(p)].filter(e => e.isDirectory && !e.name.startsWith('.')).map(e => e.name).sort(); } catch (_) { return []; } };
  const count = sel => page.evaluate(s => document.querySelectorAll(s).length, sel);
  async function partnerDelete(route) {      // the decks' door is a DELETE; tests/app_device.py posts only
    const code = 'import http.client,ssl,sys\nc=http.client.HTTPSConnection("127.0.0.1",int(sys.argv[1]),' +
                 'context=ssl._create_unverified_context(),timeout=60)\nc.request("DELETE",sys.argv[2])\nprint(c.getresponse().status)';
    const o = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args: ['-c', code, String(dev.partnerPort), route],
                                                                                stdout: 'piped'}).output();
    return Number(new TextDecoder().decode(o.stdout).trim());
  }
  await dev.turn('phone');
  const VD = D + '/youtube/videos', VP = P + '/youtube/videos';
  const vids = ls(VD).flatMap(l => ls(VD + '/' + l).map(v => l + '/' + v)).filter(v => exists(VP + '/' + v + '/video.json'));
  check(vids.length, 'a video on both: ' + vids.join(', '));
  if (vids.length) {
    const [vl, vid] = vids[0].split('/'), vsel = `[data-ah-del="video:${vid}"]`;
    await dev.open('/m/videos/');
    check(await until(async () => await count(vsel) > 0, 'the video\'s card on the shelf', {ms: 15000}), 'the videos\' shelf shows ' + vid);
    r = await dev.partnerPost('/youtube/api/delete', {video: vid});
    check(r.status === 200 && r.body.ok, 'the computer deletes it');
    await syncNow();
    check(await until(() => !exists(VD + '/' + vids[0] + '/video.json'), 'the video.json gone on the device', {ms: 60000}), 'the deletion reached the device');
    check(await count(vsel) > 0, 'the open shelf still draws its card');
    await dev.background(); await sleep(300); await dev.resume();
    check(await until(async () => await loaded() && await count(vsel) === 0, 'the video\'s card gone once shown again', {ms: 15000}), 'shown again (phone): the video\'s card is gone');
  }
  await dev.turn('tablet');
  const XD = dev.run + '/device/exercises', XP = dev.run + '/partner/exercises';
  const decks = ls(XD).flatMap(l => ls(XD + '/' + l).map(s => l + '/' + s)).filter(d => exists(XP + '/' + d + '/deck.json'));
  check(decks.length >= 2, 'two decks on both: ' + decks.join(', '));
  if (decks.length >= 2) {
    const dsel = d => `article.dk-card[data-path="${d}"]`;
    await dev.open('/exercises/');
    check(await until(async () => await count(dsel(decks[0])) > 0 && await count(dsel(decks[1])) > 0, 'both decks\' cards on the shelf', {ms: 15000}),
           'the decks\' shelf shows ' + decks[0] + ' and ' + decks[1]);
    check(await partnerDelete('/exercises/api/decks/' + decks[0]) === 200, 'the computer deletes ' + decks[0]);
    await syncNow();
    check(await until(() => !exists(XD + '/' + decks[0] + '/deck.json'), 'the deck.json gone on the device', {ms: 60000}), 'the deletion reached the device');
    check(await count(dsel(decks[0])) > 0, 'the open shelf still draws its card');
    await dev.background(); await sleep(300); await dev.resume();
    check(await until(async () => await loaded() && await count(dsel(decks[0])) === 0, 'the deck\'s card gone once shown again', {ms: 15000}), 'shown again (tablet): the deck\'s card is gone');
    check(await count(dsel(decks[1])) > 0, 'the other deck is still there');
    // a card still drawn, in the tablet form: the "already deleted" notice, light and dark
    check(await partnerDelete('/exercises/api/decks/' + decks[1]) === 200, 'the computer deletes ' + decks[1]);
    await syncNow();
    check(await until(() => !exists(XD + '/' + decks[1] + '/deck.json'), 'the deck.json gone on the device', {ms: 60000}), 'that deletion reached the device');
    await hold(dsel(decks[1]));
    await tap('#ah-sel-delete');
    const asked = await until(() => page.evaluate(() => (document.querySelector('.dk-dialog.dk-in') || {}).textContent || ''), 'the Delete dialog\'s words', {ms: 10000});
    check(/already deleted on/.test(asked) && !/bin/.test(asked), 'Delete… (tablet) says it was already deleted: ' + asked.slice(0, 160));
    if (GALLERY) {
      await page.screenshot({path: `${GALLERY}/app-already-deleted--tablet-light.png`});
      await page.evaluate(() => { localStorage.setItem('parseh_theme', 'dark'); document.documentElement.setAttribute('data-theme', 'dark'); });
      await sleep(300);
      await page.screenshot({path: `${GALLERY}/app-already-deleted--tablet-dark.png`});
      await page.evaluate(() => { localStorage.setItem('parseh_theme', 'light'); document.documentElement.setAttribute('data-theme', 'light'); });
    }
    await tap('.dk-dialog.dk-in .dk-primary');
    check(await until(async () => await count(dsel(decks[1])) === 0, 'the deck\'s card gone', {ms: 15000}), 'the deck\'s card goes');
  }
  check(!errors.length, 'no page error: ' + errors.join(' | ').slice(0, 300));
} catch (e) {
  failed('the suite stopped: ' + (e.stack || e));
} finally {
  await dev.close();
}
done();
