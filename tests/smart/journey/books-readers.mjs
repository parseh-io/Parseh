// SPDX-License-Identifier: GPL-3.0-or-later
/* EVERY BOOK ON A DEVICE CAN BE READ (a0.8.11, lib/readerpass.py): one an older Parseh left with no reader, and the whole shelf
   after the backup of everything was loaded over it, Android ending the app in the middle.  The rules: fn/books-readers.py. */
import { ROOT } from '../../lib/applaunch.mjs';
import { journey } from '../journey.mjs';

const books = tree => { const out = []; for (const l of Deno.readDirSync(tree + '/root/books')) if (l.isDirectory && !l.name.startsWith('.')) for (const b of Deno.readDirSync(`${tree}/root/books/${l.name}`))
  if (b.isDirectory && !b.name.startsWith('.')) out.push(`${l.name}/${b.name}`); return out.sort(); };
const when = (tree, b) => { try { return Deno.statSync(`${tree}/root/books/${b}/reader/index.html`).mtime.getTime(); } catch { return 0; } };

journey('books: each gets its reader on a device, after an older Parseh and after a backup', {install: 'app', form: 'phone', device: () => ({limits: true})}, async t => {
  const {dev} = t, all = books(dev.tree), without = () => all.filter(b => !when(dev.tree, b));
  t.ok(all.length > 5, 'a shelf of books', all);
  await t.until('the one that came with no reader has one', () => !without().length);

  await t.open('/m/settings/backups/'); await t.press('[data-save="everything"]');
  await t.until('the app has the file', () => dev.notices.some(n => n.title === 'Saved' && /parseh-everything/.test(n.text)));
  const file = dev.downloads + '/' + [...Deno.readDirSync(dev.downloads)].map(e => e.name).find(n => /^parseh-everything/.test(n));
  const before = Date.now();
  await t.open('/m/settings/backups/'); dev.queueFiles([file]); await t.press('[data-load="everything"]');
  await t.page.waitForSelector('.dk-sheet [data-replace]', {state: 'attached'});
  await t.page.evaluate(() => { document.querySelector('.dk-sheet [data-replace]').click(); });
  await t.press('.dk-sheet button:has-text("Load ·")');
  await t.until('the first reader is made', () => all.some(b => when(dev.tree, b) > before));
  await dev.killBySystem();
  await t.until('after a stop, every book has one again', () => !without().length && all.every(b => when(dev.tree, b) > before));
  await t.open('/m/books/');
  t.eq(await t.page.evaluate(() => [...document.querySelectorAll('.m-book.m-off')].map(c => c.textContent)), [], 'the shelf has none that cannot be opened');
  // (this tree lies outside the checkout, so a reader built in it climbs to the checkout's lib/ as no installed one does: tests/mobile_harness.py
  // built_reader; the climb stops at the first folder the two share, so only the end of the checkout's address is sure to be in it)
  const end = ROOT.split('/').filter(Boolean).reduce((s, part) => (s && `(?:${s})?`) + part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '/', '');
  const two = [all[0], 'italian/mini-it'], climb = new RegExp('(?:\\.\\./)+' + end, 'g');
  for (const b of two) { const p = `${dev.tree}/root/books/${b}/reader/index.html`; await Deno.writeTextFile(p, (await Deno.readTextFile(p)).replace(climb, '/')); }
  for (const b of two) {
    await t.open(`/books/${b}/reader/`);
    t.ok(await t.page.evaluate(() => !!document.querySelector('[data-n], .sub, .chunk')), b + ' opens');
  }
});

journey('books: one the sync brings from a computer that holds no reader of it', {install: 'app', form: 'phone', device: () => ({partner: true, limits: true})}, async t => {
  const {dev} = t, from = `${dev.run}/partner/root/books/italian/da-lontano`, rel = 'italian/da-lontano';
  await Deno.mkdir(from, {recursive: true});
  for (const f of Deno.readDirSync(`${ROOT}/tests/fixtures/books/italian/mini-it`)) if (f.isFile && !/^\.|pdf$/.test(f.name)) await Deno.copyFile(`${ROOT}/tests/fixtures/books/italian/mini-it/${f.name}`, `${from}/${f.name}`);
  const said = JSON.parse(await Deno.readTextFile(from + '/book.json'));
  await Deno.writeTextFile(from + '/book.json', JSON.stringify({...said, slug: 'da-lontano', title: 'Da lontano'}));
  const paired = await dev.pair();
  t.eq([paired.status, paired.body.error || ''], [200, ''], 'the two are paired');
  await dev.devicePost('/m/holds/api/mode', {mode: 'all'});
  await dev.devicePost('/settings/api/devices/sync-now');
  await t.until('the book is here', () => books(dev.tree).includes(rel));
  await t.until('and its reader, made here', () => !!when(dev.tree, rel));
  t.eq(when(dev.run + '/partner', rel), 0, '(the computer had none to give)');
  await t.open('/m/books/');
  t.ok(await t.page.evaluate(() => !!document.querySelector('a.m-book[href*="da-lontano"]')), 'the shelf opens it');
});

journey('books: a reader is made while the paired computer, switched off, is still being asked', {install: 'app', form: 'phone', device: () => ({partner: true, limits: true})}, async t => {
  const {dev} = t, rel = 'italian/mini-it', peers = dev.tree + '/config/peers.json';
  const paired = await dev.pair();
  t.eq([paired.status, paired.body.error || ''], [200, ''], 'the two are paired');
  const work = async () => { const r = await fetch(dev.base + '/__work', {headers: {Cookie: 'parseh_app_key=' + dev.key}}); return (await r.json()).work.filter(w => w.what === 'sync').map(w => w.phase); };
  await t.until('their first sync is over, and every book here has a reader', async () => !(await work()).length && books(dev.tree).every(b => when(dev.tree, b)));
  dev.partnerAway();
  // nine addresses, each of which takes the call and says nothing
  const deaf = Array.from({length: 9}, () => Deno.listen({hostname: '127.0.0.1', port: 0}));
  try {
    await dev.server.stop('SIGKILL');
    const doc = JSON.parse(await Deno.readTextFile(peers));
    for (const p of Object.values(doc.partners)) { p.addresses = deaf.map(l => '127.0.0.1:' + l.addr.port); p.last_ok = p.addresses[0]; }
    await Deno.writeTextFile(peers, JSON.stringify(doc));
    await Deno.remove(`${dev.tree}/root/books/${rel}/reader`, {recursive: true});
    await dev.server.start();
    await t.until('the book has its reader', () => !!when(dev.tree, rel));
    t.eq(await work(), ['asking'], 'made while the computer is still being asked');
  } finally { for (const l of deaf) l.close(); dev.partnerBack(); }
});
