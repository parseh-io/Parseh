// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT THE STUDIO'S LIBRARY SHOWS, AND KEEPS SHOWING (static/app.js, initIndex): the button that downloads what is shown, the
   button that clears every filter, the order remembered, and the filters found again on the way back from a document.
   Its menus: page/studio-home.mjs; its tags and uploads: page/studio-library.mjs.  Scene: scenes/exercises-desk.py. */
import { page } from '../stage.mjs';

const at = {scene: 'exercises/desk: three documents', open: true};
const shown = t => t.see(() => [...document.querySelectorAll('#cards .card')].filter(c => c.getClientRects().length).map(c => c.dataset.id));
const button = t => t.see(() => { const b = document.querySelector('#btn-download-shown'); return [b.textContent, b.title, document.querySelector('#download-shown').classList.contains('disabled')]; });
const pick = (t, lang) => t.press(`.parseh-langs .chip[data-pick="${lang}"]`);

page('the button that downloads what is shown', at, async t => {
  t.eq(await button(t), ['Download 3 shown', 'Download the 3 documents shown', false], 'it says how many are shown');
  await pick(t, 'fa');
  t.eq(await button(t), ['Download 1 shown', 'Download the 1 document shown', false], 'one in Persian');
  await pick(t, 'it');
  t.eq([await button(t), (await shown(t)).sort()], [['Download 2 shown', 'Download the 2 documents shown', false], [t.notes.lesson, t.notes.other].sort()], 'two in Italian');
});
page('every filter cleared at once', at, async t => {
  t.eq(await t.shown('#btn-clear-filters'), false, 'with nothing filtered there is nothing to clear');
  await pick(t, 'fa');
  t.eq(await t.shown('#btn-clear-filters'), true, 'a language picked is a filter');
  await t.press('#btn-clear-filters');
  t.eq([await t.shown('#btn-clear-filters'), (await shown(t)).length, await t.see(() => localStorage.getItem('parseh_lang'))], [false, 3, 'all'], 'cleared, the three are shown, and the language is let go');
});
page('the order of the library, kept', at, async t => {
  await t.choose('#sort', 'title');
  const order = await shown(t);
  await t.reload();
  t.eq([await t.see(() => document.querySelector('#sort').value), await shown(t)], ['title', order], 'the page opened again has the same order');
  t.eq(await t.shown('#btn-clear-filters'), false, 'which is no filter');
});
page('the filters found again on the way back from a document', at, async t => {
  const tag = async (words, shift) => { const id = await t.see(w => { const c = [...document.querySelectorAll('#tagbar .tagchip')].find(c => c.textContent.includes(w)); c.id = 'tag-' + w; return '#tag-' + w; }, words); if (shift) await t.page.keyboard.down('Shift'); await t.press(id); if (shift) await t.page.keyboard.up('Shift'); };
  const all = () => t.see(() => ({search: document.querySelector('#search').value, text: document.querySelector('#intext').checked, sort: document.querySelector('#sort').value, lang: document.querySelector('.parseh-langs .chip.on').dataset.pick, tags: document.querySelectorAll('#tagbar .tagchip.active').length, not: document.querySelectorAll('#tagbar .tagchip.excluded').length}));
  await tag('reference', true); await tag('review');
  await t.type('#search', 'Saluti'); await t.press('#intext'); await pick(t, 'it'); await t.choose('#sort', 'title');
  const as = {search: 'Saluti', text: true, sort: 'title', lang: 'it', tags: 1, not: 1};
  t.eq([await all(), await shown(t)], [as, [t.notes.lesson]], 'words, words inside, a language, a tag wanted and one not wanted leave one document');
  await t.press('#cards .card:not([hidden])');
  t.eq(await t.see(() => location.pathname), '/studio/doc/' + t.notes.lesson, 'it is opened');
  await t.press(await t.see(() => { const a = [...document.querySelectorAll('.topbar a.btn.ghost')].find(a => a.textContent.includes('Library')); a.id = 'back-to-it'; return '#back-to-it'; }));
  t.eq([await all(), await shown(t)], [as, [t.notes.lesson]], 'Library goes back to the same');
  await t.press('#btn-clear-filters');
  await t.reload();
  t.eq([await all(), (await shown(t)).length], [{search: '', text: false, sort: 'title', lang: 'all', tags: 0, not: 0}, 3], 'cleared, they stay cleared');
});
