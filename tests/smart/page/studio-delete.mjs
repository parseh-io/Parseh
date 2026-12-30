// SPDX-License-Identifier: GPL-3.0-or-later
/* A DOCUMENT DELETED, from its card's ✕ in the library and from its own page: the question in the studio's own window, what
   takes it back, and a computer that refuses (static/app.js confirmDialog and its two callers).  Scenes: scenes/studio-delete.py.
   With paired devices the question is another: page/sync-devices.mjs. */
import { page } from '../stage.mjs';

const WARNING = 'Its builds are deleted too. This cannot be undone.';
/* every way a person can be asked: the window, its words, its buttons and where the keyboard is */
const asked = t => t.see(() => { const m = document.querySelector('#modal-root .modal'); if (!m) return null; const b = m.getBoundingClientRect();
  return [m.querySelector('h3').textContent, m.querySelector('p').textContent, m.getAttribute('role') + ' ' + m.getAttribute('aria-modal'), [...m.querySelectorAll('button')].map(b => [b.textContent, b.className.includes('danger'), b.disabled]), document.activeElement.textContent,
    b.left >= 0 && b.right <= innerWidth && b.top >= 0 && b.bottom <= innerHeight]; });
const question = title => [`Delete “${title}”?`, WARNING, 'dialog true', [['Cancel', false, false], ['Delete document', true, false]], 'Cancel', true];
const toast = t => t.see(() => { const e = document.querySelector('#toast'); return e.hidden ? null : [e.textContent, e.classList.contains('err')]; });
const kept = (t, id) => t.see(id => fetch('/studio/api/docs/' + id).then(r => r.ok), id);
const at = t => t.see(() => location.pathname);
const mark = t => t.see(() => { window.__stay = true; window.__native = []; for (const w of ['confirm', 'alert', 'prompt']) window[w] = () => { window.__native.push(w); return false; }; });
// what the browser was asked in its own windows, and whether this is still the page that was opened
const stayed = t => t.see(() => [window.__stay === true, window.__native]);
const beside = async t => { await t.page.mouse.click(4, 4); await t.settle(); };
const DELETE = '#modal-root .btn.danger';
const REFUSED = [/\/studio\/(api\/docs|doc|download)\//];

/* ---------------- the card's ✕ */
const card = id => `#cards .card[data-id="${id}"]`;
const cross = async (t, id) => { await t.over(card(id)); await t.press(card(id) + ' .card-del'); };
page('a document deleted from its card', {scene: 'studio/delete: the library', open: true, refusals: REFUSED}, async t => {
  const {A, B, C} = t.notes.ids;
  await mark(t);
  await cross(t, A);
  t.eq(await asked(t), question('Del A'), 'the ✕ asks in a window: which document, what goes with it, and the keyboard on Cancel');
  t.eq([await at(t), await t.count(card(A))], ['/studio/', 1], 'the document is not opened, and is still there while the question is');
  await t.key('Tab');
  const second = (await asked(t))[4];
  await t.key('Tab');
  t.eq([second, (await asked(t))[4]], ['Delete document', 'Cancel'], 'Tab goes round the two buttons, and never to the page beneath');
  await t.key('Escape');
  t.eq([await asked(t), await kept(t, A), await t.see(s => document.activeElement === document.querySelector(s), card(A) + ' .card-del')], [null, true, true], 'Escape keeps the document, and the keyboard is back on its ✕');
  for (const [way, take] of [['a click beside the window', () => beside(t)], ['Cancel', () => t.press('#modal-root [data-x="cancel"]')]]) {
    await cross(t, A);
    await take();
    t.eq([await asked(t), await kept(t, A), await t.count(card(A))], [null, true, 1], way + ' keeps the document');
  }
  await cross(t, A);
  const list = t.holdAnswer(/GET \/studio\/api\/docs(\?|$)/), before = t.asked.length;
  await t.press(DELETE, {settle: false});
  await t.drawn();
  t.eq([await t.count(card(A)), list.seen > 0, t.asked.slice(before).map(a => a.method)[0]], [0, true, 'DELETE'], 'Delete takes the card away at once, before the list has come again');
  await list.go();
  t.eq([await asked(t), await toast(t), await kept(t, A)], [null, ['Deleted Del A', false], false], 'it is said, and the document is gone');

  await t.later('the next delete is refused');
  await cross(t, B);
  const lists = () => t.asked.filter(a => a.method === 'GET' && /^\/studio\/api\/docs(\?|$)/.test(a.path)).length, n = lists();
  await t.press(DELETE);
  t.eq([await toast(t), await asked(t)], [['Delete failed: disk is full', true], question('Del B')], 'a computer that refuses is heard in its own words, and the window stays, ready to be pressed again');
  t.eq([lists() > n, await t.count(card(B)), await kept(t, B)], [true, 1, true], 'the list is asked again all the same, and the document is there');
  await t.press(DELETE);
  t.eq([await asked(t), await t.count(card(B)), await kept(t, B)], [null, 0, false], 'pressed again, it is deleted');

  await t.later('the next delete is done, and answered as if it were not');
  await cross(t, C);
  await t.press(DELETE);
  t.eq([(await toast(t))[1], await asked(t), await t.count(card(C)), await kept(t, C)], [true, question('Del C'), 0, false], 'a delete that was done and answered with a fault: the window stays, and the card goes with the list');
  await t.press(DELETE);
  t.eq([await asked(t), await toast(t)], [null, ['“Del C” was already gone from this computer: taken off this page.', false]], 'pressed again, the document is already gone: that is what was wanted, and it is said');
  t.eq(await stayed(t), [true, []], 'all of it with no reload, and never in a window of the browser\'s own');
});

/* ---------------- the document's own page */
const menu = async t => { await t.press('details.dropdown:has(#btn-delete) > summary'); await t.press('#btn-delete'); };
page('a document deleted from its own page', {scene: 'studio/delete: a document\'s page', open: true, refusals: REFUSED}, async t => {
  const {A, B} = t.notes.ids, here = '/studio/doc/' + A;
  await mark(t);
  await menu(t);
  t.eq([await asked(t), await t.count('details.dropdown[open]')], [question('Del A'), 0], 'the same window asks, and the menu it came from is shut');
  await t.key('Escape');
  t.eq([await asked(t), await at(t), await kept(t, A), await t.see(() => document.activeElement.matches('details.dropdown:has(#btn-delete) > summary'))], [null, here, true, true], 'Escape stays on the page, with the keyboard on the menu that asked');
  for (const [way, take] of [['a click beside the window', () => beside(t)], ['Cancel', () => t.press('#modal-root [data-x="cancel"]')]]) {
    await menu(t);
    await take();
    t.eq([await asked(t), await at(t), await kept(t, A)], [null, here, true], way + ' stays on the page, and keeps the document');
  }
  await t.later('the next delete is refused');
  await menu(t);
  await t.press(DELETE);
  t.eq([await toast(t), await asked(t), await at(t), await kept(t, A)], [['Delete failed: disk is full', true], question('Del A'), here, true], 'a computer that refuses is heard, and the window stays');
  t.eq(await stayed(t), [true, []], 'never in a window of the browser\'s own');
  await t.press(DELETE);
  t.eq([await at(t), await kept(t, A), await t.count(card(A)), await t.count('#cards .card')], ['/studio/', false, 0, 2], 'pressed again, it is deleted and the library opens without it');
  await t.open('/studio/doc/' + B);
  await menu(t);
  await t.see(id => fetch('/studio/api/docs/' + id, {method: 'DELETE'}).then(r => r.status), B);
  await t.press(DELETE);
  t.eq(await at(t), '/studio/', 'a document deleted elsewhere meanwhile takes the page to the library too');
});
page('the address of a deleted document', {scene: 'studio/delete: the library', open: true, refusals: REFUSED}, async t => {
  const id = t.notes.ids.C, ask = (path, method = 'GET') => t.see(async ([p, method]) => { const r = await fetch('/studio' + p, {method}), text = await r.text(); let j = null; try { j = JSON.parse(text).error; } catch (_) { /* a page */ } return [r.status, /text\/html/.test(r.headers.get('content-type')), j]; }, [path, method]);
  await ask('/api/docs/' + id, 'DELETE');
  t.eq([await ask(`/doc/${id}`), await ask(`/doc/${id}/edit`)], [[404, true, null], [404, true, null]], 'to read or to edit, it is a page of the studio\'s');
  t.eq([await ask('/api/docs/' + id), await ask('/api/docs/' + id, 'DELETE'), await ask(`/download/${id}/md`)], [[404, false, 'document not found'], [404, false, 'document not found'], [404, false, 'document not found']], 'what a script asks is answered as a script reads it');
  await t.open('/studio/doc/' + id);
  t.eq([await t.text('h1'), await t.see(() => document.querySelector('main a').pathname), await t.see(() => document.body.innerText.includes('"error"'))], ['404', '/studio/', false], 'a person who opens it finds a way back to the library');
});
for (const theme of ['light', 'sepia', 'dark'])
  page('the question whether to delete, ' + theme, {scene: 'studio/delete: a document\'s page', open: true, storage: {parseh_theme: theme}}, async t => {
    await menu(t);
    const c = await t.see(() => { const s = e => getComputedStyle(e), m = document.querySelector('#modal-root .modal'); return {theme: document.body.dataset.theme || document.documentElement.dataset.theme || 'light', back: s(m).backgroundColor, bar: s(document.querySelector('header.topbar')).backgroundColor, ink: s(m.querySelector('h3')).color}; });
    t.ok(c.theme === theme && c.back === c.bar && c.ink !== c.back, `${theme}: the window is drawn in the theme's own colours`, c);
    await t.resize(390, 844);
    t.eq(await asked(t), question('Del A'), `${theme}: in a narrow window it is whole on the screen`);
  });
