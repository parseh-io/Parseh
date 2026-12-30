// SPDX-License-Identifier: GPL-3.0-or-later
/* THE APP'S FOOT AND ITS NOTICES.  In the app's WebView env(safe-area-inset-bottom) is 0: the app gives the gesture bar's
   height as --app-inset-bottom (lib/appbridge.js, setInsets), and all that is pinned to the foot of the screen takes the
   larger of the two.  And a notice never covers what closes what is open (lib/devkit.js railCovers). */
import { page } from '../stage.mjs';

const INSET = 24;
const inset = t => t.see(px => ParsehPage.setInsets({top: 0, right: 0, bottom: px, left: 0}), INSET);
const openAt = async (t, name) => { await t.open(t.notes.at[name]); await inset(t); await t.settle(); };
/* the lowest of what is drawn of `sel` ends above the gesture bar */
async function above(t, sel, name) {
  const m = await t.see(s => { const es = [...document.querySelectorAll(s)].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden'); return es.length ? {bottom: Math.max(...es.map(e => e.getBoundingClientRect().bottom)), H: innerHeight} : null; }, sel);
  t.ok(m && m.bottom <= m.H - INSET + 0.5, `${t.form}: ${name} ends above the gesture bar`, m);
}
const toEnd = (t, sel) => t.see(s => { const b = document.querySelector(s); b.scrollTop = b.scrollHeight; return b.scrollHeight > b.clientHeight; }, sel).then(async r => { await t.settle(); return r; });

for (const form of ['phone', 'phone-sideways']) {
  page(`above the gesture bar, ${form}`, {scene: 'app', form}, async t => {
    for (const where of ['the books', 'a reader (en)']) {
      await openAt(t, where);
      await t.press('.dk-bar-gear');
      await toEnd(t, '.pg-sheet .pg-pane-index');
      await above(t, '.pg-sheet .pg-pane-index :is(button,a[href],summary,select,input):not([hidden])', `the ⚙ sheet's last control, on ${where},`);
    }
    for (const where of ['add a book', 'a reader (en)']) {
      await openAt(t, where);
      await t.see(() => { ParsehActivity.local('Working on the gesture bar check'); });
      await t.settle();
      await above(t, '#parseh-activity .pa-pill, #parseh-activity button', `the Working pill, on ${where},`);
    }
    await openAt(t, 'the books');
    await t.see(() => Devkit.notice('a-notice', 'A drawing is ready', 'Made on the other computer.', '/m/books/'));
    await t.settle();
    await above(t, '.dk-notices[data-dkit], .dk-notice[data-dkit] button', 'a notice, and its ×,');
  });
  page(`Review later above the gesture bar, ${form}`, {scene: 'app', form}, async t => {
    await openAt(t, 'a reader (en)');
    // a dozen chunks flagged as the page flags them
    await t.see(async () => { const seen = new Set(); for (const w of document.querySelectorAll('main .w[data-c]')) { if (seen.size >= 12) break; seen.add((await ParsehLater.add(ParsehLater.record(ParsehLaterReader.record(w)))).id); } });
    await t.settle();
    await t.press('.dk-bar-gear');
    await t.press('.pg-sheet button.pg-irow[data-pg-index="app-later"]');
    await t.page.getByRole('button', {name: 'The chunks you flagged in this book'}).tap();
    await t.settle();
    t.ok(await toEnd(t, '.lp-body'), `${form}: the list of a dozen scrolls`);
    await above(t, '.lp-body li.lr:last-child', 'Review later\'s last row');
    await t.press('.lp-body li.lr:last-child .lr-x', {settle: false});
    await t.drawn();
    await above(t, '.ls.ls-show, .ls.ls-show .ls-undo', '"removed · Undo"');
  });
  page(`the LaTeX dialog above the gesture bar, ${form}`, {scene: 'app', form}, async t => {
    await openAt(t, 'the Persian editor');
    await t.see(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
    await t.keyboard(true);
    await t.press('.dk-keybar:not([hidden]) [data-dk=more]');
    // upright the row's More is a sheet; sideways a second row
    await t.press('.dk-keymore.dk-in [data-dk-key=latex], .dk-keybar-more [data-dk-key=latex]');
    await t.keyboard(false);
    await t.blur();
    await above(t, '.latex-modal-actions button', 'the LaTeX dialog\'s Cancel and Insert');
  });
}

/* ------------------------------------------------------------------ notices over a dialog */
const CLOSE = '.pr-box .pr-row:last-child > button', NAMES = ['The review is ready', 'Review taken in'];
const cards = t => t.see(() => [...document.querySelectorAll('.dk-notice')].filter(n => n.getClientRects().length && getComputedStyle(n).visibility !== 'hidden').map(n => n.querySelector('a').firstChild.textContent));
/* what a finger at the middle of `sel` touches, at every place its box can be scrolled to: what lies over it */
const over = (t, sel, scroller) => t.see(([sel, scroller]) => {
  const e = [...document.querySelectorAll(sel)].pop(), s = document.querySelector(scroller), out = new Set();
  if (!e) return ['no ' + sel];
  let on = 0;
  for (let y = 0; ; y += 24) {
    if (s) { s.scrollTop = y; s.dispatchEvent(new Event('scroll')); }
    const b = e.getBoundingClientRect(), x = b.left + b.width / 2, m = b.top + b.height / 2;
    if (m > 0 && m < innerHeight) { on++; const h = document.elementFromPoint(x, m); if (h !== e && !e.contains(h)) out.add(h && (h.className || h.tagName)); }
    if (!s || s.scrollTop + s.clientHeight >= s.scrollHeight - 1) break;
  }
  return on ? [...out] : ['never on the screen'];
}, [sel, scroller]);

for (const form of ['phone', 'phone-sideways', 'tablet', 'tablet-sideways']) {
  page(`a notice never covers what closes what is open, ${form}`, {scene: 'app/results', form}, async t => {
    const seen = () => t.wrote(/__jobs\/news\/seen/).flatMap(a => a.body.ids).length;
    const review = async () => { await t.see(() => ParsehReview.open({url: w => '__review/' + w, body: {}, noun: 'book'})); await t.settle(); };
    await t.open(t.notes.at['a reader (en)']);
    // the system's own notification refused: the results belong on the page
    await t.see(() => { window.ParsehApp = {...window.ParsehApp, notify: async () => ({shown: false})}; });
    await review();
    t.ok(await t.shown(CLOSE), 'the review is open');
    await t.later('two results');
    await t.see(() => { Devkit.news(); });
    await t.settle();
    t.eq([await t.count('.dk-notice'), await over(t, CLOSE, '.pr-back')], [2, []], 'two results come while the review is open: nothing lies over its Close');
    t.eq(seen(), 0, 'they are not said to be seen while they wait');
    await t.press(CLOSE);
    t.eq([await t.count('.pr-box'), await cards(t), seen()], [0, NAMES, 2], 'Close closes it; then both are there, and said to be seen');
    for (const way of ['Close', 'Escape', 'Back']) {
      await review();
      t.eq(await over(t, CLOSE, '.pr-back'), [], `opened over two notices, nothing lies over its Close (${way})`);
      if (way === 'Close') await t.press(CLOSE); else if (way === 'Escape') await t.key('Escape'); else await t.back();
      t.eq([await t.count('.pr-box'), await cards(t)], [0, NAMES], `${way} closes it, and the notices are back`);
    }
    for (const kind of ['sheet', 'dialog']) {
      await t.see(k => { window.__s = Devkit.sheet({title: 'A ' + k, dialog: k === 'dialog', content: '<p>words</p>'.repeat(30), actions: [{label: 'Shut it', primary: true}]}); }, kind);
      await t.settle();
      for (const [sel, name] of [['.dk-sheet[data-dkit] .dk-x', '×'], ['.dk-sheet[data-dkit] .dk-sheet-foot button', 'button']]) t.eq(await over(t, sel, '.nothing'), [], `a ${kind} of the kit's: nothing lies over its ${name}`);
      if (form === 'tablet-sideways' && kind === 'sheet') t.eq(await cards(t), NAMES, 'a sheet beside the notices leaves them where they are');
      await t.see(() => { __s.close(); });
      await t.settle();
      t.eq(await cards(t), NAMES, `the notices are back after the ${kind}`);
    }
    await t.press('.dk-notice button');
    t.eq(await cards(t), [NAMES[1]], 'a notice\'s × puts that one away');
    await t.press('.dk-notice button');
    t.eq(await t.count('.dk-notices'), 0, 'and the last one, the rail');
  });
}
/* A TAP WHILE A SHEET SLIDES IN: a finger down ends the slide, so that what it lands on is what it meets at rest */
for (const form of ['phone', 'tablet']) {
  page(`a tap while a sheet slides in, ${form}`, {scene: 'device/deck', form, open: true}, async t => {
    const TILE = '.exa-tile[data-type="flashcard:vocab"]';
    await t.press('#ad-add');
    const rest = await t.at(TILE);
    await t.back();
    for (const at of [0, 60, 120, 190]) {
      // the slide held `at` ms from its start, as a finger may find it
      await t.see(at => { document.querySelector('#ad-add').click(); const s = document.querySelector('.exa-pickersheet'); s.getBoundingClientRect(); window.__slides = () => { const a = s.getAnimations(); a.forEach(x => { x.pause(); x.currentTime = at; }); return a.length; }; }, at);
      await t.page.clock.runFor(32);
      t.ok(await t.see(() => { const n = __slides(), m = getComputedStyle(document.querySelector('.exa-pickersheet')).transform; return n > 0 && m !== 'none' && m !== 'matrix(1, 0, 0, 1, 0, 0)'; }), `${at} ms into it the sheet still slides`);
      await t.tapAt(rest.x, rest.y);
      t.eq(await t.see(() => { const f = document.querySelector('.exa-sheet.dk-in'); return f && f.dataset.type; }), 'flashcard:vocab', `a finger ${at} ms into the slide opens the tile it finds at rest`);
      for (let i = 0; i < 3 && await t.count('.dk-sheet'); i++) await t.back();
    }
  });
}
