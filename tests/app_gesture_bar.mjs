// SPDX-License-Identifier: GPL-3.0-or-later
/* ABOVE THE APP'S GESTURE BAR (a0.8.4 rc2, the Android lane's measures on rc1).  In the app's WebView
   env(safe-area-inset-bottom) is 0: the app gives the gesture bar's height only as --app-inset-bottom
   (lib/appbridge.js, ParsehPage.setInsets), 24 px on a Pixel 7.  Every element pinned to the foot of the screen takes
   the bottom inset as max(env(safe-area-inset-bottom,0px),var(--app-inset-bottom,0px)), as lib/mobile.css does.
   Driven on the launcher's device (tests/lib/applaunch.mjs), a Pixel 7 upright (412x915) and sideways (915x412), the
   inset given as the app gives it; each element opened the way a page opens it, its last control measured: it ends
   at or above innerHeight - 24.

     1. the ⚙ sheet's index (lib/pagesettings.css), scrolled to its end: "Explain the buttons"
     2. the Working pill (lib/activity.js, lib/addflow.css), on the add flow and on a reader
     3. Review later's sheet (lib/later.css) in a reader, a dozen of its chunks flagged, scrolled to its end: the last row
     4. a removal's "removed · Undo" line (lib/later.css): its Undo
     5. a Devkit notice (lib/devkit.css): its ×
     6. the LaTeX drawing dialog (markdown/app/static/app.css), from the editor's row: Cancel and Insert

   CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/app_gesture_bar.mjs */
import {startDevice, FORMS} from './lib/applaunch.mjs';
import { check, until, still, sleep, done } from './lib/check.mjs';

// the Android lane's emulator for a0.8.4 rc1, a Pixel 7 upright and sideways: added in this process only,
// so the suites that walk every form in FORMS (tests/smart/page/kit.mjs and others) keep the forms they have expectations for
FORMS['pixel7'] = {...FORMS.phone, w: 412, h: 915, dsf: 2.625, kb: 0.42, label: 'Pixel 7, upright', extra: true};
FORMS['pixel7-sideways'] = {...FORMS.phone, w: 915, h: 412, dsf: 2.625, kb: 0.60, label: 'Pixel 7, sideways', extra: true};

const INSET = 24;
// a thing drawn where the keyboard moved it: there, and standing still
async function settled(sel, what) {
  const box = () => p.evaluate(s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length);
    return e ? JSON.stringify(e.getBoundingClientRect()) : null; }, sel);
  await until(box, what, {ms: 5000});
  await still(box, what, {quiet: 200, ms: 5000});
}

const dev = await startDevice({tree: 'seeded', form: 'pixel7', headless: true, keep: !!Deno.env.get('KEEP_RUN')});
const p = dev.page;
// the app's inset, as lib/appbridge.js's setInsets puts it on <html>; and again on each page opened
const inset = () => p.evaluate(px => {
  if (window.ParsehPage && ParsehPage.setInsets) ParsehPage.setInsets({top: 0, right: 0, bottom: px, left: 0});
  else document.documentElement.style.setProperty('--app-inset-bottom', px + 'px');
  return getComputedStyle(document.documentElement).getPropertyValue('--app-inset-bottom').trim();
}, INSET);
async function open(path) {
  await dev.open(path);
  const got = await inset();
  if (got !== INSET + 'px') throw Error('the inset was not set: ' + got);
  await sleep(300);
}
async function tap(sel) {
  const r = await p.evaluate(s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length);
    if (!e) return null; e.scrollIntoView({block: 'nearest'}); const b = e.getBoundingClientRect(); return {x: b.x + b.width / 2, y: b.y + b.height / 2}; }, sel);
  if (!r) throw Error('nothing to tap: ' + sel + ' on ' + p.url());
  await p.touchscreen.tap(r.x, r.y);
  await sleep(250);
}
/* Where `sel` ends, the lowest of the elements it finds that are drawn; and the screen's height. */
const ends = sel => p.evaluate(s => {
  const es = [...document.querySelectorAll(s)].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden');
  return es.length ? {bottom: Math.round(Math.max(...es.map(e => e.getBoundingClientRect().bottom)) * 10) / 10, H: innerHeight, n: es.length} : null;
}, sel);
async function above(sel, what, form) {
  const m = await ends(sel);
  check(!!m && m.bottom <= m.H - INSET + 0.5, `${form}: ${what} ends above the gesture bar (at or above ${m ? m.H - INSET : '?'})`, m);
}

const DOC = dev.seeded.docs[0].id;

try {
  // the reader's chunks flagged as its page flags them (lib/later-reader.js), a dozen: the ⚙ sheet then has its
  // Review later group, and the sheet rows enough to scroll
  await open(dev.seeded.readers.en);
  await p.evaluate(async () => {
    const seen = new Set();
    for (const w of document.querySelectorAll('main .w[data-c]')) {
      if (seen.size >= 12) break;
      seen.add((await ParsehLater.add(ParsehLater.record(ParsehLaterReader.record(w)))).id);
    }
  });
  for (const form of ['pixel7', 'pixel7-sideways']) {
    await dev.turn(form);
    console.log('\n' + form);

    // 1. the ⚙ sheet's index, scrolled to its end: on a shelf, and on a reader (more themes, and Review later)
    for (const where of ['/m/books/', dev.seeded.readers.en]) {
      await open(where);
      await tap('.dk-bar-gear');
      await until(() => p.evaluate(() => !!document.querySelector('.pg-sheet .pg-pane-index.pg-pane-on')), 'the ⚙ sheet', {ms: 8000});
      await p.evaluate(() => { const x = document.querySelector('.pg-sheet .pg-pane-index'); x.scrollTop = x.scrollHeight; });
      await sleep(300);
      await above('.pg-sheet .pg-pane-index :is(button,a[href],summary,select,input):not([hidden])',
                  'the ⚙ sheet\'s last control ("Explain the buttons") on ' + where, form);
      await dev.back(); await sleep(300);
    }

    // 2. the Working pill: on the add flow and on a reader
    for (const where of ['/m/books/add/', dev.seeded.readers.en]) {
      await open(where);
      await p.evaluate(() => { window.__work = ParsehActivity.local('Working on the gesture bar check'); });
      await until(() => p.evaluate(() => !!document.querySelector('#parseh-activity .pa-pill') &&
                                         document.querySelector('#parseh-activity .pa-pill').getClientRects().length > 0), 'the pill', {ms: 5000});
      await sleep(300);
      await above('#parseh-activity .pa-pill, #parseh-activity button', 'the Working pill on ' + where, form);
    }

    // 3. Review later's sheet, scrolled to its end; 4. a removal's Undo
    await open(dev.seeded.readers.en);
    // in the app the book's "⚑ later" is a group of the ⚙ sheet (lib/appbar.js, app-later)
    await tap('.dk-bar-gear');
    await tap('.pg-sheet button.pg-irow[data-pg-index="app-later"]');
    await p.getByRole('button', {name: 'The chunks you flagged in this book'}).tap();
    await until(() => p.evaluate(() => document.querySelectorAll('.lp-wrap.lp-sheet:not([hidden]) .lp-body li.lr').length >= 10), 'the sheet\'s rows', {ms: 8000});
    const scroll = await p.evaluate(() => { const b = document.querySelector('.lp-body'); b.scrollTop = b.scrollHeight; return b.scrollHeight > b.clientHeight; });
    await sleep(300);
    check(scroll, `${form}: Review later's list scrolls (rows enough)`, scroll);
    await above('.lp-body li.lr:last-child', 'Review later\'s last row, scrolled to the end', form);
    await tap('.lp-body li.lr:last-child .lr-x');
    await until(() => p.evaluate(() => { const u = document.querySelector('.ls.ls-show .ls-undo'); return u && !u.hidden; }), 'the Undo line', {ms: 5000});
    await sleep(300);
    await above('.ls.ls-show, .ls.ls-show .ls-undo', 'the "removed · Undo" line and its Undo', form);
    await tap('.ls.ls-show .ls-undo');
    await dev.back(); await sleep(300);

    // 5. a Devkit notice
    await open('/m/books/');
    await p.evaluate(() => Devkit.notice('gesture-bar-check', 'A drawing is ready', 'Made on the other computer.', '/m/books/'));
    await until(() => p.evaluate(() => !!document.querySelector('.dk-notice')), 'the notice', {ms: 5000});
    await sleep(300);
    await above('.dk-notices[data-dkit], .dk-notice[data-dkit] button', 'a Devkit notice and its ×', form);

    // 6. the LaTeX drawing dialog, from the editor's row
    await open('/studio/doc/' + DOC + '/edit');
    await p.evaluate(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
    await dev.keyboard(true); await settled('.dk-keybar:not([hidden]) [data-dk=more]', 'the key row above the keyboard');
    await tap('.dk-keybar:not([hidden]) [data-dk=more]');
    // upright the row's More is a sheet; sideways a second row (tests/smart/page/studio-app-editor.mjs)
    const LATEX = '.dk-keymore.dk-in [data-dk-key=latex], .dk-keybar-more [data-dk-key=latex]';
    await until(() => p.evaluate(s => [...document.querySelectorAll(s)].some(x => x.getClientRects().length), LATEX), 'the row\'s More', {ms: 5000});
    await tap(LATEX);
    await until(() => p.evaluate(() => !!document.querySelector('.latex-modal .latex-modal-actions')), 'the LaTeX dialog', {ms: 8000});
    await dev.keyboard(false); await p.evaluate(() => document.activeElement && document.activeElement.blur());
    await settled('.latex-modal-actions button', 'the LaTeX dialog once the keyboard is gone');
    await above('.latex-modal-actions button', 'the LaTeX dialog\'s Cancel and Insert', form);
    await dev.back(); await sleep(300);
  }
} finally {
  await dev.close();
}
done();
