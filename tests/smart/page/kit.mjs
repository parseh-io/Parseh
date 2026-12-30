// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DEVICE KIT, MEASURED (lib/devkit.js, lib/devkit.css; docs/app-ui.md sections 3, 4 and 6), on its page of samples
   (/m/__kit/, tests/devkit_samples.html) in the app's seven forms, by touch.  Its functions: fn/kit.mjs.  What only
   the real server and the real recorder show: journey/kit.mjs.  The faults that prove it: faults/page-kit.mjs.json. */
import { page, FORMS, APP_FORMS } from '../stage.mjs';

const KIT = {scene: 'kit', open: true};
const kit = (name, form, fn, more = {}) => page(`kit, ${form}: ${name}`, {...KIT, form, ...more}, fn);
const html = (t, a) => t.attr('html', a);
const choose = (t, sel, from, to) => t.see(([s, a, b]) => { const f = document.querySelector(s); f.setSelectionRange(a, b); }, [sel, from, to]);

/* where the open sheet stands */
const sheetPlace = t => t.see(() => {
  const s = document.querySelector('.dk-sheet.dk-in');
  if (!s) return null;
  const r = s.getBoundingClientRect();
  return {left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: innerWidth, h: innerHeight, role: s.getAttribute('role'),
          name: (document.getElementById(s.getAttribute('aria-labelledby')) || {}).textContent, focusIn: s.contains(document.activeElement)};
});
function sheetRight(pl, kit) {
  if (!pl) return 'no sheet';
  if (kit === 'narrow') return Math.abs(pl.bottom - pl.h) < 2 && pl.left < 1 && Math.abs(pl.right - pl.w) < 1 ? '' : 'not a bottom sheet ' + JSON.stringify(pl);
  return Math.abs(pl.right - pl.w) < 1 && pl.top < 1 && Math.abs(pl.bottom - pl.h) < 2 && pl.left > 0 && pl.right - pl.left <= Math.max(480, pl.w / 2) + 1 ? '' : 'not a side sheet ' + JSON.stringify(pl);
}
const chosen = t => t.see(() => [...document.querySelectorAll('#decks li')].map(l => l.classList.contains('dk-chosen') ? 1 : 0).join(''));

for (const form of APP_FORMS) {
  const narrow = FORMS[form].kit === 'narrow', short = FORMS[form].kit === 'short', wide = FORMS[form].kit === 'wide', medium = FORMS[form].kit === 'medium';

  kit('the page, a sheet, a dialog', form, async t => {
    t.eq(await html(t, 'data-form'), t.kit, `${form}: data-form is ${t.kit}`);
    t.ok(await t.targets() > 20 && !(await t.small()).length, `${form}: every tap area at least 48 px`, await t.small());
    t.ok(await t.sideways() <= 0, `${form}: no sideways scroll`);
    await t.press('#open-sheet');
    const pl = await sheetPlace(t);
    t.eq(sheetRight(pl, t.kit), '', `${form}: the sheet is ${narrow ? 'at the bottom' : 'at the right'}`);
    t.ok(pl && pl.role === 'dialog' && pl.name && pl.focusIn, `${form}: the sheet is a named dialog with the focus in it`, pl);
    t.eq(await t.small('.dk-sheet.dk-in'), [], `${form}: every tap area in the sheet at least 48 px (its × too)`);
    await t.see(() => { window.__still = 'the same page'; });
    await t.back();
    t.eq(await t.see(() => [document.querySelectorAll('.dk-sheet').length, location.pathname, window.__still]), [0, '/m/__kit/', 'the same page'], `${form}: back closes the sheet first, and only it`);
    await t.press('#ask-name');
    const dl = await sheetPlace(t);
    const centred = dl && Math.abs((dl.left + dl.right) / 2 - dl.w / 2) < 2 && Math.abs((dl.top + dl.bottom) / 2 - dl.h / 2) < 2;
    t.ok(dl && (narrow ? Math.abs(dl.bottom - dl.h) < 2 : centred), `${form}: the dialog is ${narrow ? 'a bottom sheet' : 'centred'}`, dl);
    await t.back();
    t.eq(await t.count('.dk-sheet'), 0, `${form}: back cancels the dialog`);
  });

  kit('the select mode', form, async t => {
    await t.hold('#decks li:nth-child(2)');
    const s = await t.see(() => ({on: document.querySelector('#decks').classList.contains('dk-selecting'), n: document.querySelectorAll('#decks .dk-chosen').length,
      bar: document.querySelector('.dk-actionbar').getBoundingClientRect().toJSON(), w: innerWidth, h: innerHeight}));
    t.ok(s.on && s.n === 1, `${form}: a long press enters the select mode with that item`, s);
    t.ok(s.bar.left >= -0.5 && s.bar.right <= s.w + 0.5 && s.bar.top >= -0.5 && s.bar.bottom <= s.h + 0.5 && s.bar.height > 0, `${form}: the action bar is inside the screen`, s);
    if (short) t.ok(Math.abs(s.bar.right - s.w) < 1 && s.bar.top < 1, `${form}: the action bar is a rail at the right`, s);
    else t.ok(s.bar.bottom > s.h * 0.85, `${form}: the action bar is low`, s);
    await t.press('#decks li:nth-child(4)');
    t.eq(await t.text('.dk-actionbar .dk-count'), '2 selected', `${form}: a tap adds an item (2 selected)`);
    t.eq(await t.small('.dk-actionbar'), [], `${form}: the action bar's targets at least 48 px`);
    if (medium || wide) {
      // the centred bar is as wide as its one row: every child's middle within 20 px of the first's
      const mid = await t.see(() => [...document.querySelector('.dk-actionbar').children].filter(c => !c.hidden && c.getClientRects().length).map(c => { const r = c.getBoundingClientRect(); return r.top + r.height / 2; }));
      t.all(mid, m => Math.abs(m - mid[0]) < 20, `${form}: T3 the centred action bar holds its buttons in one row`);
    }
    await t.back();
    t.eq(await t.see(() => [document.querySelector('#decks').classList.contains('dk-selecting'), document.querySelector('.dk-actionbar').hidden]), [false, true], `${form}: back leaves the select mode`);
    // the bar's More, the range, the hold on a second row
    await t.hold('#decks li:nth-child(1)');
    await t.press('#decks li:nth-child(4)');
    const more = await t.box('[data-dk=selmore]');
    t.ok(more && more.w >= 47.5 && more.h >= 47.5, `${form}: the select bar has More (48 px)`, more);
    await t.press('[data-dk=selmore]');
    await t.press('#dk-sel-range');
    t.eq(await chosen(t), '111100', `${form}: "Select between the first and the last ticked" ticks the four`);
    await t.back();
    await t.hold('#decks li:nth-child(2)');
    await t.hold('#decks li:nth-child(5)');
    t.eq(await chosen(t), '011110', `${form}: a hold on a second row ticks everything between (decision 2)`);
  });

  kit('the steps', form, async t => {
    const st = await t.see(() => ({mode: __kit.steps.mode(), shown: [...document.querySelectorAll('#steps [data-step]')].filter(n => n.getClientRects().length).length}));
    const one = narrow || short;
    t.eq(st, one ? {mode: 'one', shown: 1} : {mode: 'all', shown: 3}, `${form}: steps ${one ? 'one per screen' : 'on one page'}`);
    if (!one) return;
    await t.see(() => { const r = document.querySelector('#steps').getBoundingClientRect(); scrollBy(0, r.top - innerHeight * 0.1); });
    await t.settle();
    const nx = await t.box('#steps [data-dk=next]');
    if (narrow) t.ok(nx.top >= nx.H * 0.6 && nx.bottom <= nx.H + 0.5, `${form}: Next is low (lower 40 %)`, nx);
    else t.ok(nx.left >= nx.W * 2 / 3 && nx.bottom <= nx.H + 0.5 && nx.top > nx.H / 2, `${form}: Next is in the right third, low`, nx);
    await t.press('#steps [data-dk=next]');
    t.eq(await t.see(() => __kit.steps.index()), 1, `${form}: Next goes to step 2`);
    await t.back();
    t.eq(await t.see(() => [__kit.steps.index(), document.querySelectorAll('.dk-sheet').length]), [0, 0], `${form}: back goes back a step`);
  });

  kit('two panes', form, async t => {
    const pn = await t.see(() => { const a = document.querySelector('#panes [data-pane=a]').getBoundingClientRect(), b = document.querySelector('#panes [data-pane=b]').getBoundingClientRect(); return {two: __kit.panes.two(), a: a.toJSON(), b: b.toJSON()}; });
    if (wide) { t.ok(pn.two && pn.a.width > 0 && pn.b.width > 0 && pn.a.right <= pn.b.left, `${form}: two panes side by side`, pn); return; }
    t.ok(!pn.two && pn.a.width > 0 && pn.b.width === 0, `${form}: one pane at a time`, pn);
    await t.press('#chapters li:nth-child(3)');
    t.eq(await t.see(() => [__kit.panes.shown(), document.querySelector('#preview h3').textContent]), ['b', 'Chapter 3'], `${form}: an item opens the second pane`);
    await t.back();
    t.eq(await t.see(() => __kit.panes.shown()), 'a', `${form}: back returns to the list`);
  });

  kit('the keyboard and its bar', form, async t => {
    await t.press('#kb');
    const at = await t.see(() => document.querySelector('#kb').value.indexOf('دوست'));
    await choose(t, '#kb', at, at + 4);
    await t.keyboard(true);
    const m = await t.see(() => {
      const bar = document.querySelector('.dk-keybar'), b = bar.getBoundingClientRect(), r = document.querySelector('#kb').getBoundingClientRect(), vv = visualViewport;
      return {hidden: bar.hidden, barTop: b.top, barBottom: b.bottom, edge: vv.offsetTop + vv.height, fTop: r.top, fBottom: r.bottom, topH: document.querySelector('.top').getBoundingClientRect().height,
              kb: document.documentElement.getAttribute('data-keyboard'), form: document.documentElement.getAttribute('data-form'), h: innerHeight};
    });
    t.eq([m.form, m.kb], [t.kit, 'up'], `${form}: the keyboard up leaves the form ${t.kit}`);
    t.ok(!m.hidden && Math.abs(m.barBottom - m.edge) < 2, `${form}: the bar rides on the keyboard's edge`, m);
    t.ok(m.fTop < m.barTop - 16 && m.fBottom > 16 && m.fTop > -m.h, `${form}: the field is in view above the bar`, m);
    if (short) t.eq(m.topH, 0, `${form}: the top bar folded with the keyboard up`);
    await t.press('.dk-keybar button:nth-of-type(2)', {scroll: false});
    t.eq(await t.see(at => { const f = document.querySelector('#kb'); return [f.value.slice(at, at + 10), document.activeElement === f]; }, at), ['[دوست]{tl}', true], `${form}: a tap on the bar wraps exactly the selection and keeps the focus`);
    await t.keyboard(false);
    t.eq(await html(t, 'data-keyboard'), null, `${form}: the keyboard down is a state gone`);
    await t.blur();
    t.ok(await t.sideways() <= 0, `${form}: still no sideways scroll at the end`);
  });

  kit('a draft, kept and brought back', form, async t => {
    await t.press('#draft');
    await t.type(null, 'سلام دنیا', {settle: false});
    await t.move(1000);
    t.eq(t.wrote(/kit%3Adraft/).map(w => w.body.value.text), ['سلام دنیا'], `${form}: a draft is on the server a moment after typing`);
    await t.reload();
    t.eq(await t.see(() => document.querySelector('#draft').value), 'سلام دنیا', `${form}: the draft is back after a reload`);
    await t.press('#draft');
    await choose(t, '#draft', 99, 99);
    await t.type(null, ' و بیشتر', {settle: false});
    await t.hide({settle: false});
    await t.drawn();
    t.eq(t.wrote(/kit%3Adraft/).map(w => w.body.value.text), ['سلام دنیا', 'سلام دنیا و بیشتر'], `${form}: going to the background saves at once`);
    await t.resume();
    await t.later('another page writes the draft');
    await t.hide();
    await t.resume();
    t.eq(await t.see(() => document.querySelector('#draft').value), 'changed on the server meanwhile', `${form}: a resume brings back what the server holds`);
  });

  kit('long work, killed and drawn again', form, async t => {
    await t.type('#draft', 'سلام دنیا');
    await t.blur();
    if (narrow || short) { await t.bring('#steps'); await t.press('#steps [data-dk=next]'); }
    await t.press('#task-start');
    await t.move(4000);
    const v = () => t.see(() => [document.querySelector('#task').hidden, document.querySelector('#task progress').value]);
    const was = await v();
    t.ok(!was[0] && was[1] >= 3 && was[1] <= 6, `${form}: the long task shows progress`, was);
    // the process killed and started again leaves the page what a new load leaves it: only the server's word
    await t.reload();
    await t.move(2000);
    const now = await v();
    t.ok(!now[0] && now[1] > was[1] && now[1] < was[1] + 6, `${form}: after a kill: the progress is drawn from the server and goes on`, [was, now]);
    t.has(await t.text('#task .dk-progress-line'), /^\d+ of 40 s$/, `${form}: after a kill: and its line`);
    t.eq(await t.see(() => [document.querySelector('#draft').value, __kit.steps.index()]), ['سلام دنیا', narrow || short ? 1 : 0], `${form}: after a kill: the draft and the step reached are back`);
  });

  kit('an IME composing', form, async t => {
    const log = () => t.text('#log');
    await t.press('#ime');
    await t.compose('にほ');
    await t.key('Enter');
    t.lacks('log: ' + await log(), 'acted', `${form}: Enter mid-composition does nothing`);
    await t.composed('日本');
    await t.key('Enter');
    t.has(await log(), /Enter acted on: .*日本/, `${form}: Enter after the composition acts`);
    await t.blur();
    await t.press('#ask-name');
    await t.compose('かな');
    await t.key('Enter');
    t.eq(await t.count('.dk-sheet.dk-dialog.dk-in'), 1, `${form}: a dialog is not confirmed by Enter mid-composition`);
    await t.composed('仮名');
    await t.key('Enter');
    t.eq(await t.count('.dk-sheet'), 0, `${form}: Enter after it closes the dialog`);
    t.has(await log(), '仮名', `${form}: Enter after it confirms the dialog`);
  });

  /* THE BRIDGE'S KEYBOARD AND INSETS: a WebView that neither resizes for the keyboard nor gives env() its insets; the
     app says both (ParsehPage.setKeyboard, setInsets), and the window does not shrink */
  kit('the bridge\'s keyboard and insets', form, async t => {
    const T = `bridge ${form}: `, side = FORMS[form].w > FORMS[form].h, ins = side ? {top: 0, bottom: 24, left: 32, right: 0} : {top: 32, bottom: 24, left: 0, right: 0};
    const kb = Math.round(FORMS[form].h * FORMS[form].kb);
    // a control outside the insets, or under the keyboard; one a body scrolls out of sight is not drawn there
    const outside = (sel, up) => t.see(([sel, ins, kb]) => { const W = innerWidth, H = innerHeight - kb, out = []; let seen = 0;
      for (const box of document.querySelectorAll(sel)) for (const c of box.getClientRects().length ? box.querySelectorAll('button,a[href],input,textarea,select,[role=button],h2') : []) {
        if (!c.getClientRects().length || getComputedStyle(c).visibility === 'hidden') continue;
        const sc = c.closest('.dk-sheet-body,.dk-keybar-row'), r = c.getBoundingClientRect(), b = sc && sc.getBoundingClientRect();
        if (b && (r.bottom <= b.top + 1 || r.top >= b.bottom - 1 || r.right <= b.left + 1 || r.left >= b.right - 1)) continue;
        seen++;
        if (r.top < ins.top - 0.5 || r.left < ins.left - 0.5 || r.right > W - ins.right + 0.5 || r.bottom > H - (kb ? 0 : ins.bottom) + 0.5) out.push((c.id || c.textContent.trim().slice(0, 16) || c.tagName) + ' ' + [r.left, r.top, r.right, r.bottom].map(Math.round));
      }
      return seen ? out : ['nothing of ' + sel + ' in sight']; }, [sel, ins, up ? kb : 0]);
    const say = async px => { await t.see(h => ParsehPage.setKeyboard(h), px); await t.settle(); };
    await t.see(i => ParsehPage.setInsets(i), ins);
    await t.settle();
    await t.press('#open-sheet');
    t.eq(await outside('.dk-sheet.dk-in', false), [], T + 'a sheet\'s controls lie inside the insets the bridge gave');
    await t.press('#sheet-field');
    await say(kb);
    let m = await t.see(() => { const s = document.querySelector('.dk-sheet.dk-in').getBoundingClientRect(), f = document.querySelector('#sheet-field').getBoundingClientRect();
      return {h: innerHeight, attr: document.documentElement.getAttribute('data-keyboard'), form: document.documentElement.getAttribute('data-form'), kb: Devkit.keyboard(), sTop: s.top, sBottom: s.bottom, fTop: f.top, fBottom: f.bottom}; });
    t.eq([m.h, m.attr, m.kb, m.form], [FORMS[form].h, 'up', kb, t.kit], T + 'the kit takes the bridge\'s keyboard: data-keyboard up, its height, the form kept');
    t.ok(m.sBottom <= m.h - kb + 1, T + 'the sheet ends above the keyboard', m);
    t.ok(m.fBottom <= m.h - kb + 1 && m.fTop >= Math.max(0, m.sTop) - 1, T + 'the sheet\'s field is in view above the keyboard', m);
    t.eq(await outside('.dk-sheet.dk-in', true), [], T + 'with the keyboard up, what the sheet shows is inside the insets and above the keyboard');
    await say(0);
    await t.blur();
    await t.back();
    await t.press('#kb');
    await say(kb);
    m = await t.see(() => { const b = document.querySelector('.dk-keybar'), r = b.getBoundingClientRect(), f = document.querySelector('#kb').getBoundingClientRect(); return {hidden: b.hidden, top: r.top, bottom: r.bottom, h: innerHeight, fTop: f.top, fBottom: f.bottom}; });
    t.ok(!m.hidden && Math.abs(m.bottom - (m.h - kb)) < 2, T + 'the keyboard bar rides on the keyboard the bridge says', m);
    t.ok(m.fTop < m.top - 16 && m.fBottom > 0, T + 'the field is in view above the bar', m);
    t.eq(await outside('.dk-keybar:not([hidden])', true), [], T + 'the bar\'s buttons inside the left and right insets');
    // a hardware keyboard: the one on the screen down, the field still focused: the bar above the gesture bar
    await say(0);
    t.eq([await html(t, 'data-keyboard'), await outside('.dk-keybar:not([hidden])', false)], [null, []], T + 'the keyboard down: the state gone, the bar\'s buttons above the gesture bar');
  });

  /* 3C: the big sheet, its head's button, its panes, the keyboard in it; the picture slot */
  kit('the big sheet and the slots', form, async t => {
    await t.press('#open-full');
    const r = await t.box('.dk-sheet.dk-full.dk-in');
    t.ok(r && (wide ? Math.abs(r.right - r.W) < 1 && r.top < 1 && Math.abs(r.bottom - r.H) < 2 && r.left > 0 && Math.abs(r.w - Math.min(1140, r.W * 0.9)) < 2
                    : r.left < 1 && r.top < 1 && Math.abs(r.right - r.W) < 1 && Math.abs(r.bottom - r.H) < 2), `${form}: the big sheet is ${wide ? 'a large side sheet (nine tenths)' : 'the whole window'}`, r);
    t.eq(await t.small('.dk-sheet.dk-in'), [], `${form}: every tap area in the big sheet at least 48 px`);
    const pv = await t.see(() => { const q = s => document.querySelector('.kit-fullpanes [data-pane=' + s + ']').getBoundingClientRect(), a = q('a'), b = q('b');
      return {aTop: a.top, aRight: a.right, bBottom: b.bottom, bLeft: b.left, bH: b.height, h: innerHeight, stacked: __kit.fullPanes.stacked(), two: __kit.fullPanes.two()}; });
    if (medium) t.ok(pv.stacked && pv.bBottom <= pv.aTop + 1 && pv.bH <= pv.h / 3 + 2 && pv.bH > 40, `${form}: the preview stands above the fields, a third of the height at most`, pv);
    else if (wide) t.ok(pv.two && pv.aRight <= pv.bLeft && pv.bH > 200, `${form}: the preview beside the fields`, pv);
    else {
      t.ok(!pv.stacked && !pv.two && pv.bH === 0, `${form}: one of fields and preview at a time`, pv);
      await t.press('#full-preview');
      t.eq([await t.see(() => __kit.fullPanes.shown()), await t.attr('#full-preview', 'aria-pressed')], ['b', 'true'], `${form}: Preview in the head swaps the fields for the preview`);
      await t.back();
      t.eq([await t.see(() => __kit.fullPanes.shown()), await t.count('.dk-sheet.dk-full.dk-in')], ['a', 1], `${form}: back from the preview returns to the fields, the sheet still open`);
    }
    // the keyboard up on the last field: the sheet spans the window that is left, the field in view in it
    await t.press('#ff-5');
    await t.see(() => { document.querySelector('.kit-fullpanes [data-pane=a]').scrollTop = 0; });
    await t.keyboard(true);
    const k = await t.see(() => { const s = document.querySelector('.dk-sheet.dk-full.dk-in').getBoundingClientRect(), f = document.activeElement, r = f.getBoundingClientRect(), bar = [...document.querySelectorAll('.dk-keybar')].find(k => !k.hidden);
      return {sTop: s.top, sBottom: s.bottom, h: innerHeight, fTop: r.top, fBottom: r.bottom, barTop: bar ? bar.getBoundingClientRect().top : innerHeight, id: f.id, kb: document.documentElement.getAttribute('data-keyboard')}; });
    t.ok(k.kb === 'up' && k.sTop < 1 && Math.abs(k.sBottom - k.h) < 2, `${form}: with the keyboard up the big sheet spans the window that is left (not counted twice)`, k);
    t.ok(k.id === 'ff-5' && k.fTop >= k.sTop - 1 && (k.fBottom <= k.barTop + 1 || (k.fTop <= k.barTop - 40 && k.fBottom - k.fTop > k.barTop - k.sTop - 40)), `${form}: the focused field is kept in view inside the sheet, above the bar`, k);
    if (medium) { const b = await t.box('.kit-fullpanes [data-pane=b]'); t.ok(b.h <= 49, `${form}: the preview folds to its title while typing`, b); }
    await t.keyboard(false);
    await t.back();
    t.eq(await t.count('.dk-sheet.dk-full'), 0, `${form}: back closes the big sheet`);
    t.eq(await t.small('#slots'), [], `${form}: the slots' targets at least 48 px`);
    t.app.files = [t.picture('apple-touch-icon.png', 'lib/icons/apple-touch-icon.png')];
    await t.press('#slots .dk-slot[data-kind=image] .dk-slot-pick');
    t.eq(await t.see(() => { const s = document.querySelector('#slots .dk-slot[data-kind=image]'); return [s.getAttribute('data-state'), !!s.querySelector('img.dk-slot-thumb'), __kit.slotImage.value()]; }), ['filled', true, 'images/apple-touch-icon.png'], `${form}: a picture chosen fills the slot (thumbnail, path)`);
    t.eq(await t.small('#slots'), [], `${form}: the filled slots' targets at least 48 px`);
    await t.press('#slots .dk-slot[data-kind=image] .dk-slot-remove');
    t.eq(await t.see(() => __kit.slotImage.value()), '', `${form}: Remove empties the slot`);
    t.ok(await t.sideways() <= 0, `${form}: no sideways scroll (3C)`);
  });

  /* 3D: the editor's pieces */
  kit('the editor\'s pieces', form, async t => {
    for (const v of ['two', 'stacked', 'one']) t.eq(await t.see(l => { __kit.p3d.layout(l); return __kit.p3d.mode(); }, v), v, `${form}: panes layout ${v} on this form`);
    await t.see(() => { __kit.p3d.layout('auto'); __kit.p3d.show('a'); });
    await t.settle();
    // a long text's caret at its end, the keyboard up: above the row, by the text's own scroll
    await t.see(() => { const x = document.querySelector('#src3d'); x.scrollIntoView({block: 'center'}); x.focus(); x.setSelectionRange(x.value.length, x.value.length); x.scrollTop = 0; });
    await t.keyboard(true);
    await t.see(() => { const x = document.querySelector('#src3d'); document.dispatchEvent(new Event('selectionchange')); Devkit.keepInView(x, document.querySelector('.dk-keybar:not([hidden])').offsetHeight); });
    await t.settle();
    const c = await t.see(() => { const c = Devkit.caret(document.querySelector('#src3d')), bar = [...document.querySelectorAll('.dk-keybar')].find(b => !b.hidden), m = bar.querySelector('[data-dk=more]').getBoundingClientRect(); return {bottom: c.bottom, top: c.top, barTop: bar.getBoundingClientRect().top, mr: m.right, ml: m.left, w: innerWidth}; });
    t.ok(c.bottom <= c.barTop + 1 && c.top >= 0, `${form}: a long text's caret at its end stands above the row (item 2)`, c);
    t.ok(c.mr <= c.w + 0.5 && c.ml >= 0, `${form}: More stays on the screen at the row's end (item 3)`, c);
    await t.press('.dk-keybar:not([hidden]) [data-dk=more]', {scroll: false});
    const more = () => t.see(() => [document.querySelectorAll('.dk-keybar:not([hidden]) .dk-keybar-more').length, document.querySelectorAll('.dk-keymore.dk-in').length]);
    if (short) t.eq([await more(), await t.see(() => document.activeElement.id)], [[1, 0], 'src3d'], `${form}: More with the keyboard up is a second row in place of the first, the keyboard kept (item 6)`);
    else t.eq(await more(), [0, 1], `${form}: More opens its sheet`);
    await t.back();
    t.eq(await more(), [0, 0], `${form}: back closes More (the first row again)`);
    await t.blur();
    await t.keyboard(false);
    if (await t.see(() => __kit.p3d.mode()) === 'one') { await t.see(() => __kit.p3d.show('b')); await t.settle(); }
    await t.see(() => __kit.l3d.toPreview(31, 0));
    await t.settle();
    t.eq(await t.see(() => __kit.l3d.fromPreview()), 31, `${form}: Devkit.lines brings the preview to a source line and reads it back (item 4)`);
    await t.see(() => document.querySelector('#pv3d [data-src-line="31"]').scrollIntoView({block: 'center'}));
    await t.settle();
    const b = await t.box('#pv3d [data-src-line="31"]');
    await t.tapAt(b.left + 20, b.top + b.h / 2);
    const pen = await t.box('.dk-pencil:not([hidden])');
    t.ok(pen && pen.w >= 47.5 && pen.h >= 47.5 && await t.count('#pv3d .dk-picked') === 1, `${form}: a tap marks the block and puts a 48 px ✎ at its corner (item 5)`, pen);
    await t.press('.dk-pencil:not([hidden])', {scroll: false});
    t.eq(await t.see(() => __kit.picked3d), 31, `${form}: the ✎ hands the block over`);
  });

  /* 3E: editing inside a video and a book */
  kit('a band over the bar, the ✎ in it', form, async t => {
    await t.see(() => { document.documentElement.classList.add('k3e'); window.__h3e = Devkit.sheet({title: 'A head the page cannot fold'}); });
    await t.settle();
    const h = await t.see(() => { const s = __h3e.el, a = s.querySelector('.dk-sheet-head h2').getBoundingClientRect(), x = s.querySelector('.dk-x').getBoundingClientRect(); return {title: a.height, xw: x.width, xh: x.height}; });
    t.ok(h.title >= 16 && h.xw >= 47.5 && h.xh >= 47.5, `${form}: a sheet's head is drawn under a page's header rules (item 1)`, h);
    await t.back();
    await t.see(() => document.documentElement.classList.remove('k3e'));
    await t.press('#band3e');
    const band = () => t.see(() => { const bar = document.querySelector('#top3e').getBoundingClientRect(), n = document.querySelector('.dk-band'), b = n.getBoundingClientRect(), e = n.querySelector('.dk-band-done'), d = e.getBoundingClientRect();
      return {bar: [bar.top, bar.height], top: b.top, h: b.height, end: b.right - d.right, w: d.width, dh: d.height, last: [...n.querySelectorAll('button')].pop() === e, words: e.textContent.trim(), dir: getComputedStyle(n).direction}; });
    let b = await band();
    t.ok(Math.abs(b.top - b.bar[0]) <= 2 && b.h >= b.bar[1] - 1 && b.last && b.end <= 40 && b.words === 'Done ✓' && b.w >= 47.5 && b.dh >= 47.5, `${form}: the band covers the bar, as tall, Done ✓ at its end, 48 px (item 5; review C3)`, b);
    await t.see(() => document.documentElement.setAttribute('dir', 'rtl'));
    b = await band();
    await t.see(() => document.documentElement.setAttribute('dir', 'ltr'));
    t.ok(b.end <= 40 && b.dir === 'ltr', `${form}: on a right-to-left page the band keeps the interface's direction, Done ✓ still at its end (review C3)`, b);
    // while the mode is on, the block's own handlers do not run; the kit marks it
    await t.see(() => { __kit.e3.pageTaps = 0; });
    await t.press('#blk3e [data-b="3"]');
    const pens = () => t.see(() => [...document.querySelectorAll('.dk-pencil')].filter(x => !x.hidden).length);
    t.eq([await t.see(() => __kit.e3.pageTaps), await pens()], [0, 1], `${form}: exclusive: the page's own taps on the block do not run, the ✎ comes (item 2)`);
    // the ✎ acts on its pointerup when the page cancels its touchend (no click follows)
    await t.see(() => { __kit.e3.cancelTouch = true; __kit.e3.picked = null; });
    await t.press('.dk-pencil:not([hidden])', {scroll: false});
    t.eq(await t.see(() => __kit.e3.picked), '3', `${form}: the ✎ acts with no click after the tap (item 3)`);
    await t.see(() => { __kit.e3.cancelTouch = false; });
    await t.back();
    t.eq(await t.see(() => [document.querySelectorAll('.dk-band').length, __kit.e3.on]), [0, false], `${form}: back closes the band (the mode off)`);
    await t.press('#blk3e [data-b="3"]');
    t.ok(await t.see(() => __kit.e3.pageTaps) > 0 && await pens() === 0, `${form}: out of the mode the page's own tap is the page's`);
    if (!wide) return;
    await t.press('#band3e');
    await t.see(() => { window.__w3e = Devkit.sheet({title: 'A side panel'}); });
    await t.settle();
    const w = await t.see(() => [document.querySelector('.dk-band').getBoundingClientRect().right, __w3e.el.getBoundingClientRect().left]);
    t.ok(w[0] <= w[1] + 1, `${form}: the band ends at the side panel's edge (item 5)`, w);
  });

  kit('a sheet under a picture, the pick bar', form, async t => {
    await t.see(() => { const r = document.querySelector('#vid3e').getBoundingClientRect(); scrollBy(0, r.top - 60); });
    await t.press('#below3e', {scroll: false});
    const s = await t.see(() => { const e = __kit.below3e.el, s = e.getBoundingClientRect(), v = document.querySelector('#vid3e').getBoundingClientRect(); return {gap: s.top - v.bottom, w: s.width, W: innerWidth, below: e.classList.contains('dk-below')}; });
    if (narrow || medium) t.ok(s.below && Math.abs(s.gap) <= 2 && Math.abs(s.w - s.W) < 1, `${form}: the sheet's top at the picture's foot, the whole width (item 4)`, s);
    else t.ok(!s.below, `${form}: the kit's own side sheet here (item 4)`, s);
    await t.see(() => document.querySelector('#f3e').focus());
    await t.keyboard(true);
    const k = await t.see(() => { const s = __kit.below3e.el, vv = visualViewport; return {foot: document.querySelector('#f3e').getBoundingClientRect().bottom, edge: vv.height + vv.offsetTop, below: s.classList.contains('dk-below'), folded: ['.dk-sheet-head', '.dk-sheet-foot'].map(x => s.querySelector(x).getClientRects().length)}; });
    t.ok(k.foot <= k.edge && !k.below, `${form}: the keyboard up: the field above it, the kit's own rules (item 4)`, k);
    if (short) t.eq(k.folded, [0, 0], `${form}: on short with the keyboard up the head and the foot fold away (item 7)`);
    await t.blur();
    await t.keyboard(false);
    await t.back();
    await t.press('#pick3e');
    const p = await t.box('.dk-pickbar');
    t.ok(p && p.bottom <= p.H + 0.5 && p.bottom >= p.H - 60 && p.left >= 0 && p.right <= p.W + 0.5 && !(await t.small('.dk-pickbar')).length, `${form}: the pick bar at the foot, on the screen, 48 px buttons (item 6)`, p);
    await t.back();
    t.eq(await t.count('.dk-pickbar'), 0, `${form}: back drops the pick bar`);
  });

  kit('what a side sheet says, rows, tiles', form, async t => {
    const side = () => t.see(() => [document.documentElement.hasAttribute('data-dk-side'), Devkit.sideOpen()]);
    await t.see(() => { window.__ev = []; document.addEventListener('devkit:side', e => __ev.push(e.detail.width)); window.__se = Devkit.sheet({title: 'A side sheet'}); });
    await t.settle();
    const so = await t.see(() => ({v: getComputedStyle(document.documentElement).getPropertyValue('--dk-side-open').trim(), w: __se.el.offsetWidth, ev: __ev.slice()}));
    if (narrow) t.eq(await side(), [false, 0], `${form}: a bottom sheet is no side sheet (no data-dk-side) (review C1)`);
    else t.eq([await side(), so.v, so.ev.includes(so.w)], [[true, so.w], so.w + 'px', true], `${form}: a side sheet open: data-dk-side, --dk-side-open its width, devkit:side fired (review C1)`);
    await t.back();
    t.eq(await side(), [false, 0], `${form}: the side sheet closed: data-dk-side gone (review C1)`);
    await t.see(() => { Devkit.sheet({title: 'A dialog', dialog: true, content: 'x'}); });
    await t.settle();
    t.eq([await t.count('.dk-dialog.dk-in'), await side()], [1, [false, 0]], `${form}: a dialog is no side sheet (review C1)`);
    await t.back();
    await t.see(() => {
      window.__rw = {edit: [], remove: [], add: 0};
      const box = document.createElement('div');
      window.__rs = Devkit.sheet({title: 'Rows', content: box});
      Devkit.rows(box, {items: ['first row', 'second row'], draw: it => it, editLabel: it => 'Change ' + it, removeLabel: it => 'Remove ' + it,
        edit: i => __rw.edit.push(i), remove: i => __rw.remove.push(i), adds: [{label: '＋ word', run: () => __rw.add++}]});
    });
    await t.settle();
    t.eq([await t.see(() => [...__rs.el.querySelectorAll('.dk-rows-row button')].map(b => b.getAttribute('aria-label'))), await t.small('.dk-sheet.dk-in')],
         [['Change first row', 'Remove first row', 'Change second row', 'Remove second row'], []], `${form}: rows: each with ✎ and ×, every target 48 px, named by its row (review C2)`);
    for (const s of ['.dk-rows-row:nth-child(2) .dk-rows-remove', '.dk-rows-row:nth-child(1) .dk-rows-edit', '.dk-rows-adds button']) await t.press(s);
    t.eq(await t.see(() => __rw), {edit: [0], remove: [1], add: 1}, `${form}: rows: × and ✎ call the page with the row, ＋ its add (review C2)`);
    await t.back();
    await t.see(() => { const box = document.createElement('div'); box.id = 'k4b'; document.body.prepend(box);
      window.__k4b = Devkit.tiles(box, {label: 'Pick', value: 'a', items: [{v: 'a', title: 'One', sub: 'the first'}, {v: 'b', title: 'Two', sub: 'the second'}, {v: 'c', title: 'Three', off: true}]}); });
    await t.settle();
    const tile = await t.box('#k4b .dk-tile[data-v=b]');
    t.ok(tile && tile.h >= 63.5 && tile.w >= 200, `4B ${form}: a tile is 64 px high and as wide as its place`, tile);
    await t.press('#k4b .dk-tile[data-v=b]');
    t.eq([await t.see(() => __k4b.value()), await t.attr('#k4b [data-v=b]', 'aria-checked'), await t.attr('#k4b [data-v=a]', 'aria-checked')], ['b', 'true', 'false'], `4B ${form}: a tap chooses it (role=radio, aria-checked)`);
    const c = await t.box('#k4b .dk-tile[data-v=c]');
    await t.tapAt(c.left + 30, c.top + c.h / 2);
    t.eq(await t.see(() => __k4b.value()), 'b', `4B ${form}: a tile that cannot be chosen is not`);
    await t.see(() => document.querySelector('#k4b [data-v=b]').focus());
    await t.key('ArrowDown');
    t.eq(await t.see(() => __k4b.value()), 'a', `4B ${form}: the arrow keys move the choice, past the one that cannot be chosen`);
  });
}

/* TURNED, on one page never loaded again: the first block a reader sees, under the page's bar, stays the first */
const ROUND = ['phone-sideways', 'tablet', 'tablet-sideways', 'split', 'phone'];
page('kit: one page turned through the forms', {...KIT, form: 'phone'}, async t => {
  await t.see(() => { window.__mark = 'not reloaded'; });
  const first = () => t.see(() => {
    const stuck = n => { for (; n; n = n.parentElement) if (/fixed|sticky/.test(getComputedStyle(n).position)) return true; return false; };
    const foot = document.querySelector('header.top').getBoundingClientRect().bottom;
    for (const n of document.querySelectorAll('p,li,h1,h2,h3,h4,h5,blockquote,pre,dt,dd,tr,[data-block],[data-item]')) { const r = n.getBoundingClientRect(); if (r.height && r.bottom > foot + 1 && !stuck(n)) return n.textContent.replace(/\s+/g, ' ').trim().slice(0, 60); } });
  const bring = async () => { await t.see(() => { const e = document.querySelector('#s-panes p.note'); scrollBy(0, e.getBoundingClientRect().top - 70); }); await t.settle(); return first(); };
  let words = await bring();
  for (const form of ROUND) {
    await t.turn(form);
    t.eq([await html(t, 'data-form'), await t.see(() => window.__mark), await first()], [FORMS[form].kit, 'not reloaded', words], `turned to ${form}: data-form ${FORMS[form].kit}, not reloaded, the same words at the top`);
  }
  // the same by the kit alone: Chromium keeps a place of its own across a turn (its scroll anchoring; Safari has none)
  await t.page.addStyleTag({content: 'html, body, body * { overflow-anchor: none !important }'});
  words = await bring();
  for (const form of ROUND) { await t.turn(form); t.eq(await first(), words, `turned to ${form}: the same words at the top by the kit alone, the browser's own keeping off`); }
  await t.press('#open-sheet');
  await t.type('#sheet-field', 'یادداشت note');
  for (const form of ROUND) {
    await t.turn(form);
    t.eq([sheetRight(await sheetPlace(t), t.kit), await t.see(() => document.querySelector('#sheet-field').value)], ['', 'یادداشت note'], `turned to ${form}: the sheet still open, ${t.kit === 'narrow' ? 'at the bottom' : 'at the right'}, the text in it`);
  }
});

/* A DRAFT'S READ ANSWERED LATE: neither the first read, back after the typing, nor a resume's, answered before the
   hide's write has landed, puts the older copy over what is on the page */
page('kit: a draft read answered late', {...KIT, form: 'phone', scene: 'kit/older draft', open: ''}, async t => {
  const v = () => t.see(() => document.querySelector('#draft').value), reads = () => t.asked.filter(a => a.method === 'GET' && /kit%3Adraft/.test(a.path)).length;
  const read = t.holdAnswer(/GET \/__drafts\/kit%3Adraft$/, {early: true});
  await t.open('/m/__kit/');
  t.eq(read.seen, 1, 'late read: the first read of the draft is out');
  await t.type('#draft', 'typed while the read was out');
  await t.move(1000);
  t.eq(t.wrote(/kit%3Adraft/).map(w => w.body.value.text), ['typed while the read was out'], 'late read: the server holds what was typed');
  await read.go();
  t.eq(await v(), 'typed while the read was out', 'late read: an answer set out before the typing does not put the older copy back');
  await t.fill('#draft', 'typed just before leaving', {settle: false});
  const write = t.holdAnswer(/PUT \/__drafts\/kit%3Adraft$/), before = reads();
  await t.hide({settle: false});
  await t.resume();
  t.eq([write.seen, reads() - before], [1, 0], 'late read: a resume\'s read waits for the hide\'s write');
  await write.go();
  t.eq(await v(), 'typed just before leaving', 'late read: a resume right after a hide keeps what was typed (its read waits for the write)');
});

/* A HARDWARE KEYBOARD (decision 6): a plain key acts with no field focused; a Ctrl chord also from a field; nothing
   while an IME composes, not even a page's own handler that forgot to ask; with a sheet open only the sheet's own */
page('kit: a hardware keyboard\'s shortcuts', {...KIT, form: 'tablet-sideways'}, async t => {
  await t.see(() => {
    window.__keys = {slash: 0, one: 0, save: 0, enter: 0, left: 0};
    Devkit.shortcut('/', () => { __keys.slash++; });
    Devkit.shortcut(['1', '2', '3', '4'], () => { __keys.one++; });
    Devkit.shortcut('ArrowLeft', () => { __keys.left++; });
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'dk-btn'; b.textContent = 'Save'; b.setAttribute('data-dk-shortcut', 'ctrl+s'); b.addEventListener('click', () => { __keys.save++; });
    document.querySelector('#s-keybar').appendChild(b);
    document.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.id === 'ime') __keys.enter++; });
  });
  const keys = async (...ks) => { for (const k of ks) await t.key(k); return t.see(() => ({...__keys})); };
  let k = await keys('/', '2', 'ArrowLeft', 'Control+s');
  t.eq([k.slash, k.one, k.left], [1, 1, 1], 'keys: with no field focused, /, a digit and an arrow reach the shortcuts');
  t.eq(k.save, 1, 'keys: Ctrl+S clicks the button marked data-dk-shortcut');
  t.eq(await html(t, 'data-hwkb'), '', 'keys: a hardware keyboard is marked (data-hwkb)');
  await t.see(() => document.querySelector('#ime').focus());
  k = await keys('/', '3');
  t.eq([k.slash, k.one, await t.see(() => document.querySelector('#ime').value)], [1, 1, '/3'], 'keys: in a field a plain key types and acts on nothing');
  t.eq((await keys('Control+s')).save, 2, 'keys: a Ctrl chord acts from a field (Ctrl+S saves what is being typed)');
  await t.compose('にほ');
  k = await keys('Control+s', 'Enter');
  t.eq([k.save, k.enter], [2, 0], 'keys: mid-composition neither Ctrl+S nor a page\'s own Enter handler fires');
  await t.composed('日本');
  t.eq((await keys('Enter')).enter, 1, 'keys: after the composition the page\'s Enter is heard again');
  await t.blur();
  await t.press('#open-sheet');
  await t.blur();
  k = await keys('/', 'Control+s');
  t.eq([k.slash, k.save], [1, 2], 'keys: with a sheet open the page\'s shortcuts do not act');
  await keys('Control+Enter');
  t.eq([await t.count('.dk-sheet'), await t.text('#log')], [0, 'sheet closed: save'], 'keys: Ctrl+Enter is the open sheet\'s primary action (Save)');
});

/* A TABLET HELD SIDEWAYS WITH A MOUSE, no touch */
page('kit: a mouse', {...KIT, form: 'tablet-mouse'}, async t => {
  t.eq(await html(t, 'data-form'), 'wide', 'mouse: the form is wide whatever the pointer');
  await t.press('#open-sheet');
  t.eq(sheetRight(await sheetPlace(t), 'wide'), '', 'mouse: a side sheet');
  await t.key('Escape');
  t.eq(await t.count('.dk-sheet'), 0, 'mouse: Escape is back, and closes the sheet');
  await t.press('#select-btn');
  await t.press('#decks li:nth-child(1)');
  t.eq(await chosen(t), '100000', 'mouse: Select, then a click selects');
  await t.press('.dk-actionbar [data-dk=seldone]');
  const visible = () => t.see(() => [...document.querySelectorAll('button,a[href],input,[role=button]')].filter(n => n.getClientRects().length && getComputedStyle(n).visibility !== 'hidden').length);
  const before = await visible(), seen = [];
  for (const s of ['#decks li:nth-child(2)', '#chapters li:nth-child(2)', '#open-sheet', '.dk-divider']) { await t.over(s); seen.push(await visible()); }
  t.all(seen, n => n === before, 'mouse: a hover adds no control');
  await t.see(() => document.querySelector('#panes').scrollIntoView());
  const s0 = await t.see(() => __kit.panes.split()), d = await t.box('.dk-divider');
  await t.drag([d.left + d.w / 2, d.top + d.h * 0.3], [d.left + d.w / 2 + 150, d.top + d.h * 0.3]);
  const s1 = await t.see(() => __kit.panes.split());
  t.ok(s1 > s0 + 5, 'mouse: the divider is dragged', [s0, s1]);
});

/* THE RECORDER, on the browser's own fake microphone: the time it shows is the page's clock */
const WEBM = /^recording-\d{8}-\d{6}\.webm$/;
page('kit: the recorder', {...KIT, form: 'phone', allow: ['microphone']}, async t => {
  const rec = () => t.attr('.dk-recorder', 'data-rec');
  await t.press('#open-rec');
  t.eq(await rec(), 'ready', 'recorder: it opens ready');
  t.has(await t.text('.dk-rec-line'), 'asks whether Parseh may use the microphone', 'recorder: Ready says the permission');
  t.ok((await t.box('[data-dk=rec]')).h >= 95, 'recorder: a 96 px Record');
  await t.press('[data-dk=rec]');
  await t.move(2000);
  t.has(await t.text('.dk-rec-time'), /^0:0[23]$/, 'recorder: recording shows the time');
  await t.press('[data-dk=rec]');
  t.eq(await rec(), 'recorded', 'recorder: Stop, and it is recorded');
  await t.press('[data-dk=use]');
  const got = await t.see(() => __kit.recorded);
  t.ok(got && got.size > 0 && got.type === 'audio/webm' && WEBM.test(got.name), 'recorder: Use it hands the recording over as the device made it (WebM/Opus, no conversion)', got);
  await t.press('#open-rec');
  await t.press('[data-dk=rec]');
  await t.move(1000);
  await t.hide();
  await t.resume();
  t.eq(await rec(), 'recorded', 'recorder: sent to the background mid-recording, it stops and keeps what was recorded');
  t.has(await t.text('.dk-rec-note'), 'stopped the recording', 'recorder: and says so');
  await t.back();
  t.eq(await t.count('.dk-recorder'), 0, 'recorder: back closes the recorder');
  await t.press('#slots .dk-slot[data-kind=audio] .dk-slot-rec');
  await t.press('[data-dk=rec]');
  await t.move(1000);
  await t.press('[data-dk=rec]');
  await t.press('[data-dk=use]');
  t.ok(/^audio\/recording-\d{8}-\d{6}\.webm$/.test(await t.see(() => __kit.slotAudio.value())) && await t.count('#slots .dk-slot[data-kind=audio] .dk-slot-play') === 1, 'a recording slot is filled by a recording (▶, the path)', await t.see(() => __kit.slotAudio.value()));
});
page('kit: the recorder refused', {...KIT, form: 'phone'}, async t => {
  await t.press('#open-rec');
  await t.see(() => { navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('denied', 'NotAllowedError')); });
  await t.press('[data-dk=rec]');
  t.eq(await t.attr('.dk-recorder', 'data-rec'), 'refused', 'recorder: refused, it says so');
  t.has(await t.text('.dk-rec-line'), /Android.s settings/, 'recorder: refused, it says how to allow it');
  t.ok(await t.shown('[data-dk=recfile]'), 'recorder: refused, it offers Choose a file');
});

/* ---------------- the kit loaded where it should be, and nowhere else */
for (const [scene, there] of [['device/shelf', true], ['device/decks', true], ['device/shelf, no app', false], ['device/decks, no app', false]])
  page('kit: loaded on ' + scene, {scene, open: true, form: there ? 'tablet' : 'desk', refusals: there ? [] : [/\/__drafts/]}, async t => {
    const got = await t.see(() => [!!window.Devkit, document.documentElement.getAttribute('data-form'), document.documentElement.getAttribute('data-app')]);
    if (there) t.eq(got, [true, 'medium', 'android'], `${scene}: the kit is loaded in the app mode and the form is set`);
    else t.eq(got.slice(0, 1).concat(got[2]), [false, null], `${scene}: outside the app the page has no kit`);
  });
