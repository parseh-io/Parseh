// SPDX-License-Identifier: GPL-3.0-or-later
/* CHOOSING WHAT A DEVICE HOLDS (a0.8.1, lane B; docs/sync.md "Choosing what a device holds"), driven on the
   launcher's device PAIRED WITH A REAL PARTNER, at a phone's width, by touch.

   The partner (a computer) holds a library of 30 things: 16 Persian books, 8 Italian books, 6 English videos.
     * the pairing's question: nothing of the library comes until it is answered, and it says this library's figures;
       *What I choose* -> a sync brings none of the 30;
     * the books' shelf: every one of them as "On <computer>", Take on one Persian book -> it comes (light); its
       reader opens with the computer STOPPED (SIGSTOP);
     * Settings: *All Persian books* ticked -> the 16 come; a later Persian book on the computer comes by itself at the
       next sync, a later Italian one does not and the shelf says "1 new on <computer>" with the card marked New;
     * the list adds up: every line's size sums to the total said;
     * the select bar never has the holding pair beside Delete…; the delete box on a device has no "Remove from this
       device only".
   Screenshots of every new screen (Chromium, a phone's width).

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_choosing.mjs [gallery dir] */
import { startDevice, PY } from './lib/applaunch.mjs';
import { check, until, sleep, failed, done } from './lib/check.mjs';

// soft, as this suite's checks always were (the toolbox's check): a failure is recorded, red at done(), and the
// suite goes on; `same` is the soft eq
const same = (got, want, m) => check(JSON.stringify(got) === JSON.stringify(want),
  m + (JSON.stringify(got) === JSON.stringify(want) ? '' : ': got ' + JSON.stringify(got) + ' want ' + JSON.stringify(want)));
const GALLERY = Deno.args[0] || '';
if (GALLERY) await Deno.mkdir(GALLERY, {recursive: true});
const dec = new TextDecoder();
const Dir = new URL('..', import.meta.url).pathname;
function sh(cmd) {
  const o = new Deno.Command('bash', {args: ['-c', cmd]}).outputSync();
  if (!o.success) throw Error(cmd + ': ' + dec.decode(o.stderr));
  return dec.decode(o.stdout);
}

const dev = await startDevice({form: 'phone', tree: 'seeded', partner: true, limits: true, headless: true});
const D = dev.run + '/device', Pt = dev.run + '/partner';
const here = rel => { try { Deno.statSync(D + '/root/' + rel); return true; } catch (_) { return false; } };
const pad = i => String(i).padStart(2, '0');
// one book of the partner's library: the seeded English book under another language's folder and name
function book(lang, slug, title) {
  sh(`mkdir -p ${Pt}/root/books/${lang} && cp -r ${D}/root/books/english/mini-en ${Pt}/root/books/${lang}/${slug}
      rm -rf ${Pt}/root/books/${lang}/${slug}/reader ${Pt}/root/books/${lang}/${slug}/audio/slow.wav`);
  const f = `${Pt}/root/books/${lang}/${slug}/book.json`;
  const m = JSON.parse(Deno.readTextFileSync(f));
  Object.assign(m, {title, title_latin: title, slug});
  Deno.writeTextFileSync(f, JSON.stringify(m));
}
try {
  console.log('\n== the partner holds 30 things; the device pairs and is asked');
  for (let i = 1; i <= 16; i++) book('persian', 'fa-' + pad(i), 'Persian book ' + i);
  for (let i = 1; i <= 8; i++) book('italian', 'it-' + pad(i), 'Italian book ' + i);
  sh(`mkdir -p ${Pt}/root/youtube/videos/english; V=$(ls -d ${D}/root/youtube/videos/english/*/ | head -1)
      for i in 1 2 3 4 5 6; do cp -r "$V" ${Pt}/root/youtube/videos/english/far-v$i-c0ffee; rm -f ${Pt}/root/youtube/videos/english/far-v$i-c0ffee/media.*
        ${PY} -c "import json,sys; f=sys.argv[1]+'/video.json'; m=json.load(open(f)); m.update(id='far-v$i-c0ffee', title='Video $i'); json.dump(m,open(f,'w'))" ${Pt}/root/youtube/videos/english/far-v$i-c0ffee; done`);
  // a Words pair the computer offers (lane G: Take from the one list is followed until the pack is here)
  sh(`cd ${Dir} && ${PY} tests/app_device.py words-pack ${Pt}/corpus/it-en.words.db 0`);
  const paired = await dev.pair({ask: true});
  same(paired.status, 200, 'paired with the real partner, the question left open');
  const st0 = (await dev.devicePost('/settings/api/devices/state')).body;
  const pid = st0.partners[0].id, pname = st0.partners[0].name;
  async function syncNow() {
    const t0 = Date.now() / 1000;
    await dev.devicePost('/settings/api/devices/sync-now', {});
    return await until(async () => {
      const s = (await dev.devicePost('/settings/api/devices/overview')).body.status.partners[pid] || {};
      return s.sent && s.sent.at > t0 && s.state === 'idle' ? s : null;
    }, 'the sync to its end', {ms: 180000, every: 700});
  }
  const farBooks = () => sh(`ls -d ${D}/root/books/persian/fa-* ${D}/root/books/italian/it-* 2>/dev/null || true`).trim().split('\n').filter(Boolean).length;
  check(await syncNow(), 'the first sync ran, in the mode "ask"');
  same(farBooks(), 0, 'nothing of the library came before the question is answered');

  const page = dev.page;
  const errors = [];
  page.on('pageerror', e => { errors.push(e.message); console.log('  pageerror:', e.message.slice(0, 300)); });
  const cdp = await page.context().newCDPSession(page);
  const vis = sel => page.locator(sel).filter({visible: true}).first();
  async function tap(sel) { const l = vis(sel); await l.evaluate(e => e.scrollIntoView({block: 'center'})); await sleep(200); await l.tap(); }
  const sheetText = () => until(() => page.evaluate(() => ([...document.querySelectorAll('.dk-sheet.dk-in')].pop() || {}).textContent || ''), 'a sheet open, with its words', {ms: 20000, every: 300});
  const hscroll = () => page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
  async function shot(name) {
    if (GALLERY) await page.screenshot({path: `${GALLERY}/${name}--chromium-phone.png`});
    check(!(await hscroll()), name + ': no sideways scroll at a phone\'s width');
  }
  async function hold(sel) {
    const r = await page.evaluate(s => { const e = document.querySelector(s); e.scrollIntoView({block: 'center'}); const b = e.getBoundingClientRect();
      return {x: b.x + b.width / 2, y: b.y + 20}; }, sel);
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: [r]});
    await sleep(800);   // a long press: devkit.js's select mode wants 500 ms held, and 800 is clearly one
    await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []});
    await until(() => page.evaluate(() => [...document.querySelectorAll('.dk-actionbar')].some(b => !b.hidden)), 'the select bar after the long press');
  }

  await dev.open('/m/settings/holds/');
  await until(() => page.evaluate(() => !!document.querySelector('[data-ah-askcard]')), 'the question\'s card', {ms: 20000});
  await shot('settings-ask-card');
  await tap('[data-ah-askcard] button');
  const q = await sheetText();
  check(/What comes onto this device\?/.test(q) && new RegExp(pname + ' holds (3\\d|[4-9]\\d) things: \\d+ (KB|MB)').test(q) && /free on this device/.test(q),
         'the question says this library\'s figures and the room here: ' + q.slice(0, 200));
  await shot('pairing-question');
  await tap('.dk-sheet.dk-in button:has-text("What I choose")');
  same(await until(() => page.evaluate(() => fetch('/m/holds/api/choices').then(r => r.json()).then(j => j.mode === 'chosen' ? j.mode : '')), 'the answer kept', {ms: 10000}), 'chosen',
     'the answer *What I choose* is kept');
  await syncNow();
  same(farBooks(), 0, 'What I choose: a sync brings none of the 30');

  console.log('\n== the shelf: On <computer>, Take one, read it with the computer stopped');
  await dev.open('/m/books/');
  const n = await until(() => page.evaluate(() => document.querySelectorAll('.app-else[data-owner^="book:persian/"], .app-else[data-owner^="book:italian/it-"]').length), 'the computer\'s books on the shelf', {ms: 15000});
  same(n, 24, 'the books\' shelf shows the 24 books of the computer, each On <computer>');
  const line = await page.evaluate(() => document.querySelector('.app-else[data-owner="book:persian/fa-01"] [data-ah-state]')?.textContent || '');
  check(new RegExp('^⇣ On ' + pname + ' · \\d+ (KB|MB)').test(line), 'the third state in its words: ' + line);
  // lane G (seen in the Android app): a title of a computer's card has its language and direction, as the shelf's own
  const ti = await page.evaluate(() => { const t = document.querySelector('.app-else[data-owner="book:persian/fa-01"] .m-btitle');
    return t && [t.getAttribute('lang'), getComputedStyle(t).direction]; });
  same(ti, ['fa', 'rtl'], 'a Persian card On <computer> is laid out right to left, its language said');
  await shot('shelf-on-computer');
  // a0.8.3 item 5: the shelf is grouped by language and a long one starts folded: Persian opened first
  await tap('.tb-head[data-tb-group="fa"]');
  await tap('.app-else[data-owner="book:persian/fa-01"] .ah-fetch');
  const ts = await sheetText();
  check(/Take · /.test(ts) && new RegExp('On ' + pname + ' · not on this device').test(ts), 'Take\'s sheet says where it is: ' + ts.slice(0, 160));
  await shot('take-sheet');
  await page.evaluate(() => { window.__beforeTake = true; });
  await tap('.dk-sheet.dk-in .dk-sheet-foot .dk-primary');
  check(await until(() => here('books/persian/fa-01/book.json'), 'the book taken', {ms: 90000}), 'Take brought the book');
  // the shelf then reloads itself once its page lists the book (lib/appholds.js, a0.8.3 item 5): a person sees the
  // card turn into an ordinary one; a navigation before that reload lands inside it
  await until(() => page.evaluate(() => !window.__beforeTake && !!document.querySelector('[data-ah-item="book:persian/fa-01"]') &&
      !document.querySelector('.app-else[data-owner="book:persian/fa-01"]')),
    'the shelf reloaded with the taken book as an ordinary card', {ms: 30000});
  // a reader is a build, never a unit's file: lane G lends the computer's; here it is copied in as in tests/smart/scenes/sync-holds.py
  sh(`cp -r ${D}/root/books/english/mini-en/reader ${D}/root/books/persian/fa-01/`);
  dev.partnerAway();
  try {
    await dev.open('/books/persian/fa-01/reader/');
    const reader = await until(async () => { const r = await page.evaluate(() => ({ok: !!document.querySelector('[data-parseh-gear], .chunk, main'), text: document.body.innerText.length}));
      return r.ok && r.text > 50 ? r : null; }, 'the reader drawn with the computer stopped', {ms: 15000})
      .catch(async e => { console.log('  ' + String(e.message).split('\n')[0]); return {ok: false, text: 0}; });   // red below, with what it saw
    check(reader.ok && reader.text > 50, 'the book reads with the computer stopped (SIGSTOP): ' + JSON.stringify(reader));
    await shot('reader-computer-stopped');
  } finally { dev.partnerBack(); }

  console.log('\n== All Persian books, a later Persian one, an Italian one announced');
  await dev.open('/m/settings/holds/');
  await until(() => page.evaluate(() => !!document.querySelector('[data-ah-rule="persian:book"]')), 'the rules grid', {ms: 20000});
  await page.evaluate(() => document.querySelector('[data-ah-rules]').scrollIntoView({block: 'start'}));
  await sleep(300);
  await shot('settings-choose');
  // lane G: each tick takes a finger on its whole cell, 48 px or more, not only on its 28 px box
  const cells = await page.evaluate(() => [...document.querySelectorAll('[data-ah-rule]')].map(i => {
    const c = i.closest('label') || i; const b = c.getBoundingClientRect(); return Math.min(b.width, b.height); }));
  check(cells.length > 0 && cells.every(v => v >= 48), 'every tick of the grid is a target of 48 px or more: ' + cells.join(','));
  // T4 (the owner, 2026-12-11): the grid heads the decks' column with the kind's one name
  same(await page.evaluate(() => [...document.querySelectorAll('.ah-grid tr:first-child th')].map(t => t.textContent).filter(Boolean)),
     ['Books', 'Videos', 'Documents', 'Exercise decks'], 'the rules grid\'s columns, "Exercise decks" the last');
  await tap('[data-ah-rule="persian:book"]');
  await until(() => page.evaluate(() => fetch('/m/holds/api/choices').then(r => r.json()).then(j => j.rules.some(r => r.lang === 'persian' && r.kind === 'book'))), 'the rule kept', {ms: 10000});
  await syncNow();
  same(sh(`ls -d ${D}/root/books/persian/fa-* | wc -l`).trim(), '16', 'the rule *Persian · Books* brought the 16');
  same(sh(`ls -d ${D}/root/books/italian/it-* 2>/dev/null | wc -l`).trim(), '0', 'and no Italian one');
  book('persian', 'fa-17', 'Persian book 17');
  book('italian', 'it-09', 'Italian book 9');
  await syncNow();
  check(here('books/persian/fa-17/book.json'), 'a later Persian book came by itself at the next sync');
  check(!here('books/italian/it-09'), 'a later Italian one did not');
  await dev.open('/m/books/');
  const nl = await until(() => page.evaluate(() => document.querySelector('[data-tb-new]:not([hidden])')?.textContent || ''), 'the shelf\'s "new on" line', {ms: 15000});
  same(nl, '1 new on ' + pname, 'the shelf says "1 new on <computer>"');
  same(await page.evaluate(() => [...document.querySelectorAll('.app-else[data-ah-new]')].map(c => c.getAttribute('data-owner'))), ['book:italian/it-09'],
     'the Italian one\'s card is marked New');
  await shot('shelf-new');

  console.log('\n== the one list adds up; the select bar and the delete box');
  await dev.open('/m/settings/holds/');
  await until(() => page.evaluate(() => !!document.querySelector('[data-ah-total]') && document.querySelectorAll('.ah-thing[data-ah-bytes]').length > 0), 'the one list and its total', {ms: 20000});
  const sum = await page.evaluate(() => ({lines: [...document.querySelectorAll('.ah-thing[data-ah-bytes]')].reduce((n, l) => n + Number(l.getAttribute('data-ah-bytes')), 0),
    total: Number(document.querySelector('[data-ah-total]').getAttribute('data-ah-total')), said: document.querySelector('[data-ah-total]').textContent,
    elsewhere: document.querySelectorAll('[data-ah-elsewhere]').length, langField: /Leave a language there/.test(document.body.textContent)}));
  check(sum.lines === sum.total && sum.total > 0, 'the list adds up: the lines\' sizes sum to the total (' + sum.lines + ' = ' + sum.total + ')');
  const head = await page.evaluate(() => document.querySelector('[data-used]')?.closest('.as-card')?.textContent || '');
  check(/^Together \d+ (KB|MB|GB), the files of the things on this device\.$/.test(sum.said) && /used by Parseh · .* free on this device/.test(head) &&
         !/Exercise decks/.test(head), 'the total, and the room free above it, said once (the kinds only in the one list): ' + sum.said + ' / ' + head.slice(0, 120));
  same([sum.elsewhere, sum.langField], [15, false], 'On <computer> only lists the 15 not here (9 Italian books, 6 videos), each with Take; the language field is gone');
  await page.locator('select[data-tb-f="kind"]').selectOption('book');
  await sleep(400);
  await shot('settings-one-list');
  await dev.open('/m/books/');
  await until(() => page.evaluate(() => !!document.querySelector('.tb-shelf [data-ah-del][data-ah-item="book:persian/fa-02"]')), 'the taken book on the shelf, with its delete', {ms: 15000});
  // its group opened (the take bar's: the book's own language, which this suite's copies leave as the seeded book's)
  const grp = await page.evaluate(() => { const n = document.querySelector('[data-ah-item="book:persian/fa-02"]'); return n.classList.contains('tb-folded') ? n._tbg : null; });
  if (grp !== null) {
    await tap('.tb-head[data-tb-group="' + grp + '"]');
    await until(() => page.evaluate(() => !document.querySelector('[data-ah-item="book:persian/fa-02"]').classList.contains('tb-folded')), 'its group unfolded');
  }
  await hold('.tb-shelf [data-ah-item="book:persian/fa-02"]');
  const bar = await page.evaluate(() => [...document.querySelectorAll('.dk-actionbar')].filter(b => !b.hidden).map(b => b.textContent).join('|'));
  check(/Where it is/.test(bar) && /Delete…/.test(bar) && !/Remove from this device|Leave on|Take/.test(bar),
         'the select bar: Where it is… and Delete…, never the holding pair beside Delete: ' + bar);
  await shot('select-bar');
  await tap('.dk-actionbar:not([hidden]) button:has-text("Where it is")');
  const w = await sheetText();
  check(/“Persian book 2” · where it is/.test(w) && new RegExp('Leave on ' + pname).test(w) && /nothing deleted anywhere/.test(w),
         'Where it is: the state, and Leave on <computer>: ' + w.slice(0, 200));
  await shot('where-it-is');
  await tap('.dk-sheet.dk-in button:has-text("Keep it here")');
  const box = await page.evaluate(() => window.ParsehSync ? null : 'no ParsehSync on the shelf');
  if (box) {
    // the delete box is drawn by lib/syncpage.js; asked of the server as the box asks
    const dc = (await dev.devicePost('/settings/api/devices/delete-choice', {kind: 'book', id: 'persian/fa-02'})).body;
    same([dc.device, dc.here && dc.here.reason], [true, 'device'], 'the delete box on a device: no "Remove from this device only" (delete-choice says device)');
  } else {
    page.evaluate(() => { window.__asked = ParsehSync.askDelete({kind: 'book', id: 'persian/fa-02'}, {title: 'Persian book 2'}); });
    const dt = await until(() => page.evaluate(() => document.querySelector('[data-sync-delete]')?.textContent || ''), 'the delete box', {ms: 10000});
    check(/Delete on every device/.test(dt) && !/Remove from this device only/.test(dt) && /Where it is → Leave on/.test(dt),
           'the delete box on a device: Delete on every device, no "Remove from this device only", and where room is made: ' + dt.slice(0, 200));
    await shot('delete-box');
  }
  console.log('\n== a Words pair taken from the one list');
  await dev.open('/m/settings/holds/');
  await until(() => page.evaluate(() => !!document.querySelector('[data-ah-take-pair="it-en"]')), 'the pair\'s Take', {ms: 20000});
  await page.locator('select[data-tb-f="kind"]').selectOption('pair');
  await sleep(400);
  await tap('[data-ah-take-pair="it-en"]');
  const came = await until(() => page.evaluate(() => { const li = document.querySelector('[data-ah-pair="it-en"]');
    return li && /On this device/.test(li.textContent) && !li.querySelector('[data-ah-take-pair]') ? li.textContent : ''; }), 'the pair On this device', {ms: 30000});
  check(came && (() => { try { return Deno.statSync(dev.tree + '/corpus/it-en.words.db').size > 0; } catch (_) { return false; } })(), 'a pair taken from the list is drawn On this device once its pack is here: ' + came);
  await shot('words-pair-taken');
  same(errors.filter(e => /appholds|devkit|AppHolds|syncpage/.test(e)), [], 'no page error from the scripts');
} catch (e) {
  console.log(e);
  failed('the suite stopped: ' + String(e && e.message || e).split('\n')[0]);
} finally {
  await dev.close();
}
done();
